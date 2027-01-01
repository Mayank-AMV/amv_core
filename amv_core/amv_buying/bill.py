"""A supplier's bill on ERPNext's own Purchase Invoice: what is checked when it is saved, the owner's Approve and Send back, and what the page shows.

The rules are in bill_rules.py, the GST in bill_totals.py, the fields in bill_fields.py. A bill is one with a printed total (lantav_bill_total); any
other purchase invoice stays ERPNext's own, except that the AI may never submit, cancel or delete one, whatever roles its user has."""

import frappe
from frappe.utils import flt, getdate

from amv_core.amv_ai_approvals.ai_requests import ai_user
from amv_core.amv_buying import bill_rules as rules
from amv_core.amv_buying.bill_fields import BILL, NEW_ARRIVALS, receiving_place
from amv_core.amv_buying.bill_view import NO_PDF, view
from amv_core.amv_products.products import hsn_from_bill
from amv_core.amv_products.store import PRODUCT, price_rows

PRINTED = ("cost", *rules.GST, "total")
MONEY_ROLES = {"System Manager", "Accounts Manager", "Accounts User"}


def by_ai():
	return frappe.session.user == ai_user()


def is_bill(doc):
	return bool(flt(doc.get("lantav_bill_total"))) and not doc.get("is_return")


def _stop(problems, title="The bill does not add up"):
	if problems:
		frappe.throw("<ul>" + "".join(f"<li>{frappe.utils.escape_html(p)}</li>" for p in problems) + "</ul>", title=title)


def _printed(doc):
	return {k: doc.get(f"lantav_bill_{k}") for k in PRINTED}


def _line(row):
	return {"qty": row.qty, "price": row.lantav_bill_price, "percent": row.lantav_bill_percent, **_printed(row)}


# ---------- hooks.py doc_events ----------

def prepare(doc, method=None):
	"""before_validate: everything ERPNext needs is set from the printed figures; a bill that does not add up is not saved."""
	_set_approval(doc)
	if not is_bill(doc):
		# rent and other services stay ERPNext's own bills; goods come only with the figures of the paper
		if by_ai() and not doc.get("is_return") and frappe.db.exists("Item", {"name": ("in", [r.item_code for r in doc.items if r.item_code] or [""]), "is_stock_item": 1}):
			frappe.throw("A bill for goods that the AI enters needs its printed cost, GST and total.", title="Printed total missing")
		return
	_check_dates_and_number(doc)
	place = receiving_place(doc.company)
	if not place:
		frappe.throw(f"The place {NEW_ARRIVALS} is missing for {doc.company}. It is made by the next update of the app.")
	doc.update({"update_stock": 1, "set_warehouse": place, "disable_rounded_total": 1, "ignore_pricing_rule": 1})
	if doc.is_new():
		doc.allocate_advances_automatically = 1  # ERPNext's own switch; on the page the owner can choose Pay later
	problems = []
	prices = price_rows([r.item_code for r in doc.items])
	listed = set(frappe.get_all(PRODUCT, filters={"item": ("in", [r.item_code for r in doc.items])}, pluck="item"))
	for row in doc.items:
		problems += [f"Row {row.idx}, {row.item_name or row.item_code}: {p}" for p in _prepare_line(doc, row, place, prices, row.item_code in listed)]
	problems += rules.bill_problems([_line(r) for r in doc.items], _printed(doc))
	_stop(problems)


def _prepare_line(doc, row, place, prices, listed):
	line = _line(row)
	problems = rules.line_problems(line)
	if not row.lantav_bill_hsn:
		problems.append("the HSN on the bill is missing")
	if row.lantav_role not in rules.ROLES or not row.lantav_belongs:
		problems.append("it is not said which product it is or belongs to")
	if problems:
		return problems
	cpl, since = _in_force(prices.get((row.item_code, "basic")), doc.bill_date)
	mrp, _since = _in_force(prices.get((row.item_code, "mrp")), doc.bill_date)
	try:
		found = rules.discounts(line, cpl, listed)
	except rules.BillError as e:
		return [str(e)]
	row.update({
		"warehouse": place, "rate": flt(row.lantav_bill_cost) / flt(row.qty), "price_list_rate": 0, "discount_percentage": 0, "discount_amount": 0,
		"gst_hsn_code": row.lantav_bill_hsn, "lantav_cpl": cpl, "lantav_mrp": mrp, "lantav_cpl_from": since, "lantav_discount_kind": found["kind"],
		"lantav_dealer_price": float(found["dealer_price"]), "lantav_dealer_percent": float(found["dealer"]),
		"lantav_extra_percent": float(found["extra"]), "lantav_off_cpl": float(found["overall"]),
	})
	return []


def _in_force(rows, day):
	"""(price, since when) on the day of the bill; a price that starts later does not count."""
	past = sorted((str(r.valid_from or ""), flt(r.rate)) for r in rows or [] if str(r.valid_from or "") <= str(getdate(day)))
	return (past[-1][1], past[-1][0] or None) if past else (0, None)


def _set_approval(doc):
	"""Whatever was sent: the status changes only here, in approve and in send_back."""
	before = None if doc.is_new() else frappe.db.get_value(BILL, doc.name, ["lantav_approval", "lantav_sent_back"], as_dict=True)
	doc.lantav_approval = rules.status_after(by_ai(), before and before.lantav_approval)
	doc.lantav_sent_back = "" if doc.lantav_approval != rules.SENT_BACK else before.lantav_sent_back


def _check_dates_and_number(doc):
	if not (doc.bill_no and doc.bill_date):
		frappe.throw("The bill's number and date are missing.")
	same = frappe.get_all(BILL, filters={"supplier": doc.supplier, "bill_no": doc.bill_no, "docstatus": ("<", 2), "name": ("!=", doc.name or "")}, fields=["name", "bill_date"])
	for other in same:
		if not other.bill_date or rules.same_year(other.bill_date, getdate(doc.bill_date)):
			frappe.throw(f"Bill {doc.bill_no} is entered already: {other.name}", title="Same bill twice")
	doc.lantav_received_on = doc.lantav_received_on or doc.bill_date
	if getdate(doc.lantav_received_on) < getdate(doc.bill_date):
		frappe.throw("The goods cannot be received before the date of the bill.")
	# the goods enter the stock, and the GST is claimed, in the month they arrived
	doc.update({"set_posting_time": 1, "posting_date": doc.lantav_received_on})


def finish(doc, method=None):
	"""before_save and before_submit, after every app's own checks: ERPNext's totals are the printed ones, to the paisa."""
	if not is_bill(doc):
		return
	doc.calculate_taxes_and_totals()  # once more: now the advances of this bill are known
	notes, problems = [], []
	for row in doc.items:
		for tax in rules.GST:
			try:
				used, adjusted = rules.gst_of(row.net_amount, row.get(f"{tax}_rate"), row.get(f"lantav_bill_{tax}"))
			except rules.BillError as e:  # a GST on the bill that has no tax row in ERPNext
				problems.append(f"Row {row.idx}, {row.item_name}, {tax.upper()}: {e}")
				continue
			row.set(f"{tax}_amount", float(used))
			if adjusted:
				notes.append(f"{row.item_name}: {tax.upper()} app {rules.inr(used - adjusted)}, bill {rules.inr(used)}, adjusted by {abs(adjusted)}")
	doc.lantav_gst_note = "\n".join(notes)
	booked = {t: sum(flt(r.tax_amount_after_discount_amount) for r in doc.taxes if r.get("gst_tax_type") == t) for t in rules.GST}
	for word, ours, bill in (("cost", doc.net_total, doc.lantav_bill_cost), *((t.upper(), booked[t], doc.get(f"lantav_bill_{t}")) for t in rules.GST),
	                         ("total", doc.grand_total, doc.lantav_bill_total)):
		if rules.paisa(ours) != rules.paisa(bill):
			problems.append(f"ERPNext makes a {word} of {rules.inr(ours)}, the bill says {rules.inr(bill)}")
	_stop(problems)


def check_submit(doc, method=None):
	"""before_submit, also for ERPNext's own Submit button."""
	keep_from_ai(doc)
	finish(doc)
	if doc.lantav_approval in (rules.WAITING, rules.SENT_BACK):
		frappe.only_for("System Manager")
		if doc.lantav_approval == rules.SENT_BACK:
			frappe.throw("This bill was sent back. It can be approved once it is corrected.", title="Sent back")
	if is_bill(doc):
		_check_pdf(doc)
	if is_bill(doc) or doc.lantav_approval:
		doc.lantav_approval = rules.APPROVED


def _check_pdf(doc):
	file = frappe.db.get_value("File", {"file_url": doc.lantav_bill_pdf}, ["is_private", "file_name"], as_dict=True) if doc.lantav_bill_pdf else None
	if not file:
		frappe.throw(NO_PDF, title="PDF missing")
	if not file.is_private or not (file.file_name or "").lower().endswith(".pdf"):
		frappe.throw("The original bill has to be a PDF and a private file.", title="PDF")


def confirm_hsn(doc, method=None):
	"""on_submit: the HSN on the bill counts for the product (Rule Book C2); the change stands in the history of AMV Products."""
	if not is_bill(doc) or "System Manager" not in frappe.get_roles():
		return
	for code, hsn in {r.item_code: r.lantav_bill_hsn for r in doc.items}.items():
		hsn_from_bill(code, hsn, doc.bill_no)


def keep_from_ai(doc, method=None, *args):
	if by_ai():
		frappe.throw(f"{doc.name}: the AI may not submit, cancel, delete or rename purchase bills.", title="Not allowed")


# ---------- the page ----------

def _owner_only():
	frappe.only_for("System Manager")
	if by_ai():
		frappe.throw("Only the owner decides here, never the AI.", frappe.PermissionError)


def _waiting(name, modified):
	"""The bill as the owner saw it: anything changed meanwhile has to be looked at again."""
	doc = frappe.get_doc(BILL, name)
	if doc.docstatus or doc.lantav_approval != rules.WAITING:
		frappe.throw(f"Bill {doc.bill_no} does not wait for approval any more.")
	if str(doc.modified) != str(modified):
		frappe.throw(f"Bill {doc.bill_no} was changed meanwhile. Reload it and look again.", title="Changed meanwhile")
	return doc


@frappe.whitelist(methods=["POST"])
def approve(name, modified):
	_owner_only()
	_waiting(name, modified).submit()


@frappe.whitelist(methods=["POST"])
def send_back(name, modified, reason):
	_owner_only()
	reason = (reason or "").strip()
	if not reason:
		frappe.throw("Write what should be corrected.")
	doc = _waiting(name, modified)
	doc.db_set({"lantav_approval": rules.SENT_BACK, "lantav_sent_back": reason})
	doc.add_comment("Info", f"sent this bill back: {frappe.utils.escape_html(reason)}")


@frappe.whitelist()
def bill_view(name):
	"""One bill for the page. Cost and discounts are for the owner and accounts only."""
	doc = frappe.get_doc(BILL, name)
	doc.check_permission("read")
	if not MONEY_ROLES & set(frappe.get_roles()):
		frappe.throw("The cost of a bill is shown to the owner and accounts only.", frappe.PermissionError)
	advances = frappe.get_all("Payment Entry", filters={"party_type": "Supplier", "party": doc.supplier, "company": doc.company, "docstatus": 1, "payment_type": "Pay"},
	                          fields=["unallocated_amount", "paid_to"], limit_page_length=0)
	free = sum(flt(a.unallocated_amount) for a in advances)
	older = 0
	if not doc.docstatus:
		drafts = frappe.get_all(BILL, filters={"supplier": doc.supplier, "company": doc.company, "docstatus": 0, "lantav_bill_total": (">", 0), "allocate_advances_automatically": 1, "name": ("!=", name)},
		                        fields=["bill_date", "bill_no", "lantav_bill_total"], limit_page_length=0)
		older = sum(flt(d.lantav_bill_total) for d in drafts if (str(d.bill_date), d.bill_no) < (str(doc.bill_date), doc.bill_no))
	return {**view(doc.as_dict(), [r.as_dict() for r in doc.items], free, older, _hsn_changes(doc) if not doc.docstatus else (), _other_terms(doc) if not doc.docstatus else (), [a.paid_to for a in advances if flt(a.unallocated_amount)]),
	        "may_decide": "System Manager" in frappe.get_roles() and not by_ai(), "modified": str(doc.modified)}


def _other_terms(doc):
	"""The supplier's usual payment terms count unless the order or the bill has its own; that is said before the approval."""
	usual = frappe.db.get_value("Supplier", doc.supplier, "payment_terms")
	if usual and usual != doc.payment_terms_template:
		return [f"Terms: {doc.payment_terms_template or 'own due date'} (usual: {usual})"]
	return []


def _hsn_changes(doc):
	ours = dict(frappe.get_all("Item", filters={"name": ("in", [r.item_code for r in doc.items])}, fields=["name", "gst_hsn_code"], as_list=True, limit_page_length=0))
	rows = {r.item_code: r for r in doc.items}
	return [(r.item_name, ours.get(c) or "", r.lantav_bill_hsn) for c, r in rows.items() if (ours.get(c) or "") != r.lantav_bill_hsn]
