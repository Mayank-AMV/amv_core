"""AMV Buying - a supplier's bill on this site's real ERPNext. Sandbox only; every test is rolled back, so no bill, stock or ledger entry stays."""

import io

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_ai_approvals.ai_requests import ai_user
from amv_core.amv_ai_approvals.constants import SITE_KIND_KEY
from amv_core.amv_buying import bill, bill_rules as rules
from amv_core.amv_buying.bill_fields import BILL, LINE, bill_fields, line_fields, receiving_place
from amv_core.amv_buying.bill_totals import SupplierBill
from amv_core.amv_products.tests.test_feed import CODE, ProductTest

NUMBER = "ZZ-AMVTEST-BILL"
HSN, OTHER_HSN = "94016100", "94036000"


def line(qty=3, price=90, percent=7, cost=251.10, cgst=22.60, sgst=22.60, total=296.30, **more):
	"""The test product has a CPL of 100: dealer price 90 (10 %), then 7 % extra."""
	return {"item_code": CODE, "qty": qty, "lantav_bill_price": price, "lantav_bill_percent": percent, "lantav_bill_cost": cost, "lantav_bill_cgst": cgst,
	        "lantav_bill_sgst": sgst, "lantav_bill_total": total, "lantav_bill_hsn": HSN, "lantav_role": "Product", "lantav_belongs": "ZZ AMV bench", **more}


def half_paisa():
	"""GST of 50.50 is 4.545: Godrej prints 4.55 on each line (9.10), ERPNext alone makes 9.09 of the two."""
	return line(qty=1, price=50.50, percent=0, cost=50.50, cgst=4.55, sgst=4.55, total=59.60)


class TestSetup(UnitTestCase):
	def test_fields(self):
		for doctype, fields in ((BILL, bill_fields()), (LINE, line_fields())):
			meta = frappe.get_meta(doctype)
			for f in fields:
				self.assertTrue(meta.has_field(f["fieldname"]), f"{doctype}: {f['fieldname']}")

	def test_every_company_has_the_receiving_place(self):
		for company in frappe.get_all("Company", filters={"is_group": 0}, pluck="name"):
			self.assertTrue(receiving_place(company), company)

	def test_our_sums_are_added_to_erpnexts_bill(self):
		self.assertIsInstance(frappe.new_doc(BILL), SupplierBill)


class BillTest(ProductTest):
	def setUp(self):
		if frappe.conf.get(SITE_KIND_KEY) != "sandbox":
			self.skipTest("only on the sandbox")
		if not frappe.db.exists("User", ai_user()):
			self.skipTest("no AI user on this site")
		super().setUp()
		self.assertFalse(frappe.db.exists(BILL, {"bill_no": NUMBER}), "a test bill was left behind")
		self.company = frappe.db.get_value("Company", {"is_group": 0}, ["name", "gstin"], as_dict=True)
		self.supplier = frappe.db.get_value("Supplier", {"gstin": ("like", f"{self.company.gstin[:2]}%"), "disabled": 0}, "name")
		self.template = frappe.db.get_value("Purchase Taxes and Charges Template", {"company": self.company.name, "title": ("like", "Input GST In-state%")}, "name")
		self.assertTrue(self.supplier and self.template, "the sandbox needs a supplier with a GST number of our state and the tax template Input GST In-state")
		self.approved()

	def draft(self, *lines, user=None, **more):
		from erpnext.controllers.accounts_controller import get_taxes_and_charges

		lines = list(lines) or [line()]
		foot = {f"lantav_bill_{k}": round(sum(x.get(f"lantav_bill_{k}", 0) for x in lines), 2) for k in ("cost", "cgst", "sgst", "total")}
		doc = frappe.get_doc({"doctype": BILL, "supplier": self.supplier, "company": self.company.name, "bill_no": NUMBER, "bill_date": "2026-11-28",
		                      "taxes_and_charges": self.template, "items": lines, **foot, **more})
		for tax in get_taxes_and_charges("Purchase Taxes and Charges Template", self.template):
			doc.append("taxes", tax)
		frappe.set_user(user or ai_user())
		try:
			return doc.insert(ignore_permissions=True)  # the locks must hold even for someone with every right
		finally:
			frappe.set_user("Administrator")

	def pdf(self, doc, private=1):
		from pypdf import PdfWriter

		paper, out = PdfWriter(), io.BytesIO()
		paper.add_blank_page(200, 200)
		paper.write(out)
		file = frappe.get_doc({"doctype": "File", "file_name": f"{NUMBER}.pdf", "content": out.getvalue(), "is_private": private,
		                       "attached_to_doctype": BILL, "attached_to_name": doc.name}).insert(ignore_permissions=True)
		doc.reload()
		doc.db_set("lantav_bill_pdf", file.file_url)
		return frappe.get_doc(BILL, doc.name)

	def refused(self, words, call, *args, **kwargs):
		with self.assertRaises(frappe.ValidationError) as stop:
			call(*args, **kwargs)
		self.assertIn(words, str(stop.exception))


class TestDraft(BillTest):
	def test_the_ai_draft_waits_with_the_figures_of_the_paper(self):
		doc = self.draft(lantav_approval=rules.APPROVED)  # whatever it sends
		row = doc.items[0]
		self.assertEqual((doc.docstatus, doc.lantav_approval, str(doc.posting_date)), (0, rules.WAITING, "2026-11-28"))
		self.assertEqual((doc.net_total, doc.total_taxes_and_charges, doc.grand_total), (251.10, 45.20, 296.30))
		self.assertEqual((row.warehouse, row.gst_hsn_code, row.cgst_amount, row.sgst_amount), (receiving_place(self.company.name), HSN, 22.60, 22.60))
		self.assertEqual((row.lantav_cpl, row.lantav_mrp, row.lantav_discount_kind), (100, 118, rules.IN_STEPS))
		self.assertEqual((row.lantav_dealer_price, row.lantav_dealer_percent, row.lantav_extra_percent, row.lantav_off_cpl), (90, 10, 7, 16.3))

	def test_gst_line_by_line(self):
		doc = self.draft(half_paisa(), half_paisa())
		self.assertEqual(([t.tax_amount for t in doc.taxes], doc.grand_total, doc.lantav_gst_note), ([9.10, 9.10], 119.20, ""))
		doc.reload()
		doc.save()  # a second save changes nothing
		self.assertEqual(([t.tax_amount for t in doc.taxes], doc.grand_total), ([9.10, 9.10], 119.20))

	def test_one_paisa_is_adjusted_and_said(self):
		doc = self.draft(line(cgst=22.61, total=296.31))
		self.assertEqual((doc.items[0].cgst_amount, doc.items[0].sgst_amount, doc.grand_total), (22.61, 22.60, 296.31))
		self.assertIn("adjusted by 0.01", doc.lantav_gst_note)

	def test_a_bill_that_does_not_add_up_is_not_saved(self):
		self.refused("GST at 9%", self.draft, line(cgst=22.62, total=296.32))
		self.refused("price x quantity less discount", self.draft, line(cost=251.20, total=296.40))
		self.refused("above the CPL", self.draft, line(qty=1, price=101, percent=0, cost=101, cgst=9.09, sgst=9.09, total=119.18))
		self.refused("HSN on the bill is missing", self.draft, line(lantav_bill_hsn=""))
		self.refused("which product", self.draft, line(lantav_role=""))
		self.refused("the lines make a total", self.draft, lantav_bill_total=296.31)
		self.refused("no CPL", self.draft, bill_date="2026-11-03")  # the price list starts on 4 Nov

	def test_same_bill_twice(self):
		self.draft()
		self.refused("entered already", self.draft)
		self.refused("entered already", self.draft, bill_no=f" {NUMBER.lower()} ")

	def test_received_before_the_bill(self):
		self.refused("cannot be received before", self.draft, lantav_received_on="2026-11-27")

	def terms(self, days):
		name = f"ZZ AMV test {days} days"
		frappe.get_doc({"doctype": "Payment Terms Template", "template_name": name, "terms": [
			{"invoice_portion": 100, "due_date_based_on": "Day(s) after invoice date", "credit_days": days}]}).insert(ignore_permissions=True)
		return name

	def test_payment_terms_of_the_supplier(self):
		frappe.db.set_value("Supplier", self.supplier, "payment_terms", self.terms(15))
		doc = self.draft(lantav_received_on="2026-12-20")  # the goods came after the due date: it still counts from the bill
		self.assertEqual((str(doc.due_date), str(doc.posting_date), len(doc.payment_schedule)), ("2026-12-13", "2026-12-20", 1))
		self.assertEqual(bill.bill_view(doc.name)["look"], [])

	def test_this_bill_has_its_own_terms(self):
		frappe.db.set_value("Supplier", self.supplier, "payment_terms", self.terms(15))
		doc = self.draft(payment_terms_template=self.terms(30))
		self.assertEqual(str(doc.due_date), "2026-12-28")
		self.assertEqual(bill.bill_view(doc.name)["look"], ["Terms: ZZ AMV test 30 days (usual: ZZ AMV test 15 days)"])

	def test_pay_later(self):
		doc = self.draft()
		self.assertEqual(doc.allocate_advances_automatically, 1)
		doc.update({"allocate_advances_automatically": 0, "advances": []})
		doc.save()
		doc.reload()
		self.assertEqual((doc.allocate_advances_automatically, doc.total_advance, doc.outstanding_amount), (0, 0, 296.30))
		self.assertEqual((bill.bill_view(doc.name)["foot"]["paid"], bill.bill_view(doc.name)["foot"]["to_pay"]), (0, 296.30))

	def test_other_bills_stay_erpnexts_own(self):
		own = [{"item_code": CODE, "qty": 1, "rate": 50.50, "warehouse": receiving_place(self.company.name)}] * 2
		doc = self.draft(*own, user="Administrator")
		self.assertEqual(([t.tax_amount for t in doc.taxes], doc.lantav_approval or ""), ([9.09, 9.09], ""))
		self.refused("needs its printed", self.draft, *own, bill_no=NUMBER + "-2")  # goods, by the AI
		rent = frappe.get_doc({"doctype": BILL, "supplier": self.supplier, "items": [{"item_name": "Rent", "qty": 1, "rate": 100}]})
		frappe.set_user(ai_user())
		bill.prepare(rent)  # a service: allowed, and it waits
		self.assertEqual(rent.lantav_approval, rules.WAITING)


class TestDecision(BillTest):
	def test_the_ai_can_only_draft(self):
		doc = self.pdf(self.draft())
		frappe.set_user(ai_user())
		doc.flags.ignore_permissions = True
		self.refused("the AI may not", doc.submit)
		self.refused("the AI may not", frappe.delete_doc, BILL, doc.name, ignore_permissions=True)
		for call in (bill.approve, bill.send_back):
			self.assertRaises(frappe.PermissionError, call, doc.name, str(doc.modified), *(["x"] if call is bill.send_back else []))
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(BILL, doc.name, ["docstatus", "lantav_approval"]), (0, rules.WAITING))

	def test_no_approval_without_a_private_pdf(self):
		doc = self.draft()
		self.refused("PDF", bill.approve, doc.name, str(frappe.db.get_value(BILL, doc.name, "modified")))
		doc = self.pdf(doc, private=0)
		self.refused("private file", bill.approve, doc.name, str(doc.modified))

	def test_approve_books_the_bill_to_the_paisa(self):
		doc = self.pdf(self.draft(line(lantav_bill_hsn=OTHER_HSN)))
		bill.approve(doc.name, str(doc.modified))
		doc = frappe.get_doc(BILL, doc.name)
		self.assertEqual((doc.docstatus, doc.lantav_approval, doc.grand_total), (1, rules.APPROVED, 296.30))
		stock = frappe.get_all("Stock Ledger Entry", filters={"voucher_no": doc.name, "is_cancelled": 0}, fields=["warehouse", "actual_qty", "stock_value_difference"])
		self.assertEqual([(s.warehouse, s.actual_qty, round(s.stock_value_difference, 2)) for s in stock], [(receiving_place(self.company.name), 3, 251.10)])
		ledger = frappe.get_all("GL Entry", filters={"voucher_no": doc.name, "is_cancelled": 0}, fields=["account", "debit", "credit"])
		self.assertEqual(round(sum(g.debit - g.credit for g in ledger), 2), 0)
		taxes = {t.account_head for t in doc.taxes}
		self.assertEqual(sorted(round(g.debit, 2) for g in ledger if g.account in taxes), [22.60, 22.60])
		self.assertEqual((self.value("gst_hsn_code"), self.value("lantav_hsn_status")), (OTHER_HSN, "Confirmed"))  # the HSN of the bill counts

	def pay(self, kind, amount, **more):
		choices = bill._pay_choices(self.company.name)
		mode, account = next((m for m, t in choices["modes"] if t == kind), None), next((a for a, _label, t in choices["accounts"] if t == kind), None)
		self.assertTrue(mode and account, f"the sandbox needs a mode of payment and an account of the type {kind}")
		return {"mode": mode, "account": account, "amount": amount, "number": "ZZ1", "date": choices["today"], "open": 296.30, **more}

	def credit(self, doc):
		"""None of the supplier's advance, whatever stands in the sandbox."""
		bill.use_advance(doc.name, str(doc.modified), 0)
		return frappe.get_doc(BILL, doc.name)

	def test_approve_and_pay_now_then_the_rest(self):
		doc = self.credit(self.pdf(self.draft()))
		cash = self.pay("Cash", 100)
		bill.approve(doc.name, str(doc.modified), frappe.as_json(cash))
		doc.reload()
		self.assertEqual((doc.docstatus, doc.outstanding_amount), (1, 196.30))
		foot = bill.bill_view(doc.name)["foot"]
		self.assertEqual(([p["amount"] for p in foot["paid_by"]], foot["to_pay"], foot["paid"]), ([100], 196.30, 0))
		entry = frappe.get_doc("Payment Entry", foot["paid_by"][0]["name"])
		self.assertEqual((entry.docstatus, entry.party, entry.paid_from, entry.paid_to, entry.paid_amount, entry.unallocated_amount), (1, doc.supplier, cash["account"], doc.credit_to, 100, 0))
		self.refused("reload", bill.pay_bill, doc.name, str(doc.modified), self.pay("Cash", 50))  # the page still showed the old open amount
		bill.pay_bill(doc.name, str(doc.modified), self.pay("Bank", 196.30, open=196.30))
		self.assertEqual(frappe.db.get_value(BILL, doc.name, "outstanding_amount"), 0)
		self.assertIsNone(bill.bill_view(doc.name)["pay"])

	def test_a_wrong_payment_books_nothing(self):
		doc = self.credit(self.pdf(self.draft()))
		self.refused("more than the open", bill.approve, doc.name, str(doc.modified), self.pay("Cash", 300))
		self.assertEqual(frappe.db.get_value(BILL, doc.name, "docstatus"), 0)
		self.refused("is not booked", bill.pay_bill, doc.name, str(doc.modified), self.pay("Cash", 100))

	def test_part_of_the_advance(self):
		doc = self.credit(self.pdf(self.draft()))
		self.assertEqual((doc.total_advance, doc.outstanding_amount), (0, 296.30))
		now = bill.bill_view(doc.name)["foot"]["advance_now"]
		if now < 200:
			self.skipTest("no advance left with the supplier on this site")
		bill.use_advance(doc.name, str(doc.modified), 120.50)
		doc.reload()
		doc.save()  # a second save changes nothing
		self.assertEqual((doc.total_advance, doc.outstanding_amount), (120.50, 175.80))
		self.refused("of the advance can be used", bill.use_advance, doc.name, str(doc.modified), 296.31)
		bill.approve(doc.name, str(doc.modified), self.pay("Cash", 75.80, open=175.80))  # all three: advance, now, credit
		self.assertEqual(frappe.db.get_value(BILL, doc.name, "outstanding_amount"), 100)
		self.assertEqual([p["amount"] for p in bill.bill_view(doc.name)["foot"]["paid_by"]], [75.80])

	def test_the_ai_cannot_pay(self):
		doc = self.pdf(self.draft())
		pay = self.pay("Cash", 100)
		frappe.set_user(ai_user())
		self.assertRaises(frappe.PermissionError, bill.pay_bill, doc.name, str(doc.modified), pay)
		self.assertRaises(frappe.PermissionError, bill.use_advance, doc.name, str(doc.modified), 1)

	def test_changed_meanwhile(self):
		doc = self.pdf(self.draft())
		self.refused("changed meanwhile", bill.approve, doc.name, "2026-01-01 00:00:00")

	def test_send_back_then_corrected(self):
		doc = self.pdf(self.draft())
		self.refused("Write what", bill.send_back, doc.name, str(doc.modified), " ")
		bill.send_back(doc.name, str(doc.modified), "Wrong product")
		doc.reload()
		self.assertEqual((doc.lantav_approval, doc.lantav_sent_back), (rules.SENT_BACK, "Wrong product"))
		self.refused("sent back", doc.submit)  # also with ERPNext's own button
		doc = frappe.get_doc(BILL, doc.name)
		frappe.set_user(ai_user())
		doc.save(ignore_permissions=True)
		self.assertEqual((doc.lantav_approval, doc.lantav_sent_back), (rules.WAITING, ""))

	def test_the_page(self):
		doc = self.pdf(self.draft(line(lantav_bill_hsn=OTHER_HSN)))
		v = bill.bill_view(doc.name)
		named = [what for _group, rows in v["changes"] for what, _now, _after in rows]
		for account in {doc.items[0].expense_account, *(x.account_head for x in doc.taxes if x.tax_amount)}:  # the accounts ERPNext will book to
			self.assertIn(account.rsplit(" - ", 1)[0], named)
		self.assertEqual((v["waiting"], v["may_decide"], v["stop"], v["foot"]["total"], v["foot"]["gst_rate"]), (True, True, [], 296.30, 18))
		self.assertIn(["HSN · ZZ AMV test bench", HSN, OTHER_HSN], dict(v["changes"])["Product"])
		frappe.set_user(ai_user())
		self.assertTrue(bill.by_ai())
		if bill.MONEY_ROLES & set(frappe.get_roles()):
			self.assertFalse(bill.bill_view(doc.name)["may_decide"])
		else:
			self.assertRaises(frappe.PermissionError, bill.bill_view, doc.name)

	def test_the_rules_are_switched_on(self):
		events = frappe.get_hooks("doc_events")[BILL]
		for event, name in (("before_validate", "prepare"), ("before_save", "finish"), ("before_submit", "check_submit"), ("on_submit", "confirm_hsn"),
		                    ("before_cancel", "keep_from_ai"), ("on_trash", "keep_from_ai"), ("before_rename", "keep_from_ai")):
			self.assertIn(f"amv_core.amv_buying.bill.{name}", events[event])
