"""AMV Buying - the rules without a database (they also run on a PC). Figures are invented."""

import unittest
from decimal import Decimal

from amv_core.amv_buying import bill_rules as rules
from amv_core.amv_buying.approvals import BUYING
from amv_core.amv_buying.bill_view import NO_PDF, advance, due, named_now, view

LINE = {"qty": 2, "price": 1000, "percent": 7, "cost": 1860, "cgst": 167.4, "sgst": 167.4, "igst": 0, "total": 2194.8}
FOOT = {"cost": 1860, "cgst": 167.4, "sgst": 167.4, "igst": 0, "total": 2194.8}


def row(**more):
	return {"item_name": "Chair (Brown)", "item_code": "A1", "qty": 2, "lantav_bill_hsn": "94016100", "lantav_order_no": "W1", "lantav_role": "Product", "lantav_belongs": "Chair",
	        "lantav_cpl": 1200, "lantav_mrp": 1416, "lantav_discount_kind": rules.IN_STEPS, "lantav_dealer_price": 1000, "lantav_dealer_percent": 16.6667,
	        "lantav_extra_percent": 7, "lantav_off_cpl": 22.5, "lantav_packets": 2, "lantav_packet_codes": "B1 Body\nB2", "cgst_rate": 9, "sgst_rate": 9,
	        **{f"lantav_bill_{k}": LINE[k] for k in ("cost", "cgst", "sgst", "igst", "total")}, **more}


def bill(**more):
	return {"bill_no": "X1", "bill_date": "2026-11-28", "supplier_name": "S", "docstatus": 0, "lantav_approval": rules.WAITING, "lantav_bill_pdf": "/private/files/x1.pdf",
	        **{f"lantav_bill_{k}": v for k, v in FOOT.items()}, **more}


class TestMoney(unittest.TestCase):
	def test_half_a_paisa_goes_up(self):
		self.assertEqual(rules.paisa("0.125"), Decimal("0.13"))  # to the even side it would be 0.12
		self.assertEqual(rules.gst_of(50.5, 9, 4.55), (Decimal("4.55"), 0))  # 4.545

	def test_rupees(self):
		self.assertEqual([rules.inr(x) for x in (0, 999, 1000, 1467829.89, -12345.5)], ["₹0.00", "₹999.00", "₹1,000.00", "₹14,67,829.89", "-₹12,345.50"])


class TestPayNow(unittest.TestCase):
	CHOICES = {"modes": [["Cash", "Cash"], ["UPI", "Bank"], ["Any", "General"]], "accounts": [["Cash - A", "Cash", "Cash"], ["HDFC - A", "HDFC", "Bank"]]}

	def problems(self, **more):
		pay = {"mode": "UPI", "account": "HDFC - A", "amount": 500, "number": "U1", "date": "2026-11-28", "open": 800, **more}
		return rules.pay_problems(pay, 800, self.CHOICES, "2026-11-28", "2026-12-01")

	def test_a_right_payment(self):
		self.assertEqual(self.problems(), [])
		self.assertEqual(self.problems(mode="Cash", account="Cash - A", number="", amount=800), [])
		self.assertEqual(self.problems(mode="Any"), [])

	def test_what_stops_it(self):
		for words, more in (("more than the open", {"amount": 800.01}), ("to pay now is missing", {"amount": 0}), ("to pay now is missing", {"amount": -1}), ("to pay now is missing", {"amount": 1.005}),
		                    ("does not go with", {"mode": "Cash"}), ("number is missing", {"number": " "}), ("mode of payment", {"mode": "x"}), ("account is missing", {"account": "x"}),
		                    ("in the future", {"date": "2026-12-02"}), ("is an advance", {"date": "2026-11-27"}), ("date of the payment is missing", {"date": ""}), ("reload", {"open": 900})):
			self.assertEqual(len(self.problems(**more)), 1, more)
			self.assertIn(words, self.problems(**more)[0])


class TestGst(unittest.TestCase):
	def test_one_paisa_is_set_to_the_bill(self):
		self.assertEqual(rules.gst_of(1000, 9, 90.01), (Decimal("90.01"), Decimal("0.01")))
		self.assertEqual(rules.gst_of(1000, 9, 89.99), (Decimal("89.99"), Decimal("-0.01")))

	def test_more_stops(self):
		for printed in (90.02, 89.98, 0, 60):
			self.assertRaises(rules.BillError, rules.gst_of, 1000, 9, printed)
		self.assertRaises(rules.BillError, rules.gst_of, 1000, 0, 90)  # GST on the bill, none in ERPNext


class TestBill(unittest.TestCase):
	def test_a_right_line_and_bill(self):
		self.assertEqual(rules.line_problems(LINE), [])
		self.assertEqual(rules.bill_problems([LINE], FOOT), [])

	def test_a_wrong_figure_is_named(self):
		self.assertEqual(len(rules.line_problems({**LINE, "cost": 1860.01})), 2)
		self.assertEqual(len(rules.line_problems({**LINE, "total": 2194.81})), 1)
		self.assertEqual(rules.line_problems({**LINE, "qty": 0}), ["the quantity is missing"])
		for key in FOOT:
			self.assertEqual(len(rules.bill_problems([LINE], {**FOOT, key: FOOT[key] + 0.01})), 1, key)


class TestDiscounts(unittest.TestCase):
	def test_below_the_cpl_in_steps(self):
		d = rules.discounts(LINE, 1250, True)
		self.assertEqual((d["kind"], d["dealer_price"], d["dealer"], d["extra"], d["overall"]), (rules.IN_STEPS, 1000, 20, 7, Decimal("25.6")))

	def test_at_the_cpl_the_printed_one_is_overall(self):
		d = rules.discounts(LINE, 1000, True)
		self.assertEqual((d["kind"], d["dealer_price"], d["overall"]), (rules.OVERALL, 0, 7))

	def test_above_or_without_cpl_stops(self):
		self.assertRaises(rules.BillError, rules.discounts, LINE, 999, True)
		self.assertRaises(rules.BillError, rules.discounts, LINE, 0, True)
		self.assertEqual(rules.discounts(LINE, 0, False)["kind"], rules.NOT_GIVEN)  # something that is in no price list


class TestApproval(unittest.TestCase):
	def test_status(self):
		self.assertEqual(rules.status_after(True, rules.SENT_BACK), rules.WAITING)
		self.assertEqual(rules.status_after(True, None), rules.WAITING)
		self.assertEqual([rules.status_after(False, x) for x in (rules.WAITING, rules.SENT_BACK, None)], [rules.WAITING, rules.SENT_BACK, ""])

	def test_same_year(self):
		self.assertTrue(rules.same_year("2026-04-01", "2027-03-31"))
		self.assertFalse(rules.same_year("2026-03-31", "2026-04-01"))

	def test_same_number(self):
		for other in (" 10005JI11167877 ", "10005ji11167877", "10005JI 11167877"):
			self.assertTrue(rules.same_number("10005JI11167877", other))
		self.assertFalse(rules.same_number("10005JI11167877", "10005JI11167876"))

	def test_what_waits_in_buying(self):
		self.assertEqual([(w.doctype, w.mark) for w in BUYING.waiting], [("Purchase Invoice", ("lantav_approval", rules.WAITING))])


class TestView(unittest.TestCase):
	def test_our_name_and_the_suppliers_name_stand_apart(self):
		x = view(bill(), [row(item_name="Chair, seat (Toffee)", item_code="C1", lantav_bill_words="CHR Seat Tofe")], colours={"C1": "Toffee"})["lines"][0]
		self.assertEqual((x["item"], x["colour"], x["bill_name"]), ("Chair, seat", "Toffee", "CHR Seat Tofe"))
		x = view(bill(), [row(item_name="Mirror (bought separately)")])["lines"][0]
		self.assertEqual((x["item"], x["colour"], x["bill_name"]), ("Mirror (bought separately)", "", ""))

	def test_a_booked_bill_shows_the_name_of_today(self):
		rows = named_now([row(item_name="Chair body", item_code="C1"), row(item_name="Gone", item_code="C2")], {"C1": "Chair, body"})
		self.assertEqual([x["item"] for x in view(bill(docstatus=1), rows)["lines"]], ["Chair, body", "Gone"])

	def test_new_piece_codes_are_said_before_the_approval(self):
		v = view(bill(), [row()], new_pieces=[("Body", [], ["P1", "P2"])])
		self.assertEqual(dict(v["changes"])["Product"], [["Piece codes · Body", "None", 2]])

	def test_the_codes_inside_a_complete_code_have_no_cost(self):
		inside = [{"code": "P-1", "name": "Seat", "qty": 1}]
		x = view(bill(), [row()], parts={row()["item_code"]: inside})["lines"][0]
		self.assertEqual((x["parts"], x["cost"]), (inside, view(bill(), [row()])["lines"][0]["cost"]))
		self.assertEqual(view(bill(), [row()])["lines"][0]["parts"], [])

	def test_oldest_bill_is_paid_first(self):
		self.assertEqual(advance(300, 1000, 400), (300, 0, 300))
		self.assertEqual(advance(300, 1000, 900), (100, 200, 0))
		self.assertEqual(advance(300, 1000, 1200), (0, 300, 0))

	def test_a_waiting_bill(self):
		v = view(bill(), [row()], free=5000)
		self.assertEqual((v["foot"]["pieces"], v["foot"]["packages"], v["foot"]["off_cpl"], v["foot"]["gst_rate"]), (2, 2, 22.5, 18))
		self.assertAlmostEqual(v["foot"]["list_price"] - v["foot"]["off_amount"], v["foot"]["cost"], 2)
		self.assertEqual((v["lines"][0]["each"], v["lines"][0]["gst"], v["lines"][0]["packet_codes"]), (930, 334.8, [{"code": "B1", "name": "Body"}, {"code": "B2", "name": ""}]))
		self.assertEqual((v["stop"], v["orders"], [name for name, _rows in v["changes"]]), ([], ["W1"], ["Stock", "GST", "Total", "Payment"]))
		self.assertEqual(dict(v["changes"])["GST"], [["CGST", "–", "₹167.40"], ["SGST", "–", "₹167.40"], ["Total ITC", "–", "₹334.80"]])
		self.assertEqual(dict(v["changes"])["Total"], [["Stock + GST", "–", "₹2,194.80"]])
		self.assertEqual(dict(v["changes"])["Payment"], [["Advance\n(S)", "₹5,000.00", "₹2,805.20"]])
		self.assertEqual(v["foot"]["advance_left"], 2805.2)

	def test_without_pdf_no_approval_and_a_new_hsn_is_shown(self):
		v = view(bill(lantav_bill_pdf=""), [row()], hsn_changes=[("Chair", "94036000", "94016100")])
		self.assertEqual(v["stop"], [NO_PDF])
		self.assertEqual(dict(v["changes"])["Product"], [["HSN · Chair", "94036000", "94016100"]])

	def test_an_advance_chosen_by_hand(self):
		v = view(bill(allocate_advances_automatically=0, total_advance=1000, advances=[{"reference_name": "PAY-2", "allocated_amount": 1000}]), [row()], free=5000)["foot"]
		self.assertEqual((v["advance_now"], v["payments"], v["paid"], v["to_pay"], v["advance_left"]), (5000, ["PAY-2"], 1000, 1194.8, 4000))

	def test_no_advance_means_credit(self):
		v = view(bill(), [row()], free=0)
		self.assertEqual((v["foot"]["advance_now"], v["foot"]["to_pay"]), (0, 2194.8))
		self.assertEqual([what for what, _now, _after in dict(v["changes"])["Payment"]], ["Payable\n(S)"])

	def test_paid_after_the_approval(self):
		v = view(bill(docstatus=1, lantav_approval=rules.APPROVED, total_advance=1000, outstanding_amount=194.8), [row()], paid_by=[{"name": "PAY-3", "account": "Cash - AMVL", "amount": 1000}])
		self.assertEqual((v["foot"]["paid_by"], v["foot"]["to_pay"], v["changes"]), ([{"name": "PAY-3", "account": "Cash", "amount": 1000}], 194.8, []))

	def test_the_accounts_are_named(self):
		taxes = [{"gst_tax_type": "cgst", "account_head": "Input Tax CGST - AMVL"}, {"gst_tax_type": "sgst", "account_head": "Input Tax SGST - AMVL"}]
		v = view(bill(taxes=taxes, credit_to="Creditors - AMVL", payment_schedule=[{"due_date": "2026-12-13", "invoice_portion": 100}]), [row(expense_account="Stock In Hand - AMVL")],
		         free=1000, advance_accounts=["Advances to Suppliers - AMVL"])
		self.assertEqual((v["foot"]["advance_account"], v["foot"]["payable_account"], v["foot"]["payments"]), ("Advances to Suppliers", "Creditors", []))
		paid = view(bill(advances=[{"reference_name": "PAY-1", "allocated_amount": 5}, {"reference_name": "PAY-2", "allocated_amount": 0}]), [row()], free=5000)
		self.assertEqual(paid["foot"]["payments"], ["PAY-1"])
		self.assertEqual([what for _group, rows in v["changes"] for what, _now, _after in rows],
		                 ["Stock In Hand", "Input Tax CGST", "Input Tax SGST", "Total ITC", "Stock + GST", "Advances to Suppliers\n(S)", "Creditors · due 13-12-2026\n(S)"])

	def test_what_is_left_to_pay_has_its_dates(self):
		half = [{"due_date": "2026-12-13", "invoice_portion": 50}, {"due_date": "2026-12-28", "invoice_portion": 50}]
		self.assertEqual(due(100.01, half), [["2026-12-13", 50.01], ["2026-12-28", 50.0]])
		self.assertEqual((due(0, half), due(10, [])), ([], [["", 10.0]]))

	def test_pay_later_leaves_the_advance_alone(self):
		v = view(bill(allocate_advances_automatically=0, payment_schedule=[{"due_date": "2026-12-13", "invoice_portion": 100}]), [row()], free=5000, notes=["Payment terms: x"])
		self.assertEqual((v["foot"]["paid"], v["foot"]["to_pay"], v["foot"]["advance_left"], v["look"]), (0, 2194.8, 5000, ["Payment terms: x"]))
		self.assertEqual(dict(v["changes"])["Payment"], [["Advance\n(S)", "₹5,000.00", "₹5,000.00"], ["Payable · due 13-12-2026\n(S)", "–", "₹2,194.80"]])

	def test_sent_back_or_booked_does_not_wait(self):
		self.assertEqual((view(bill(lantav_approval=rules.SENT_BACK), [row()])["waiting"], view(bill(docstatus=1), [row()])["changes"]), (False, []))
