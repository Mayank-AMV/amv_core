"""A supplier's bill on ERPNext's own Purchase Invoice: what is checked when it is saved, the owner's Approve and Send back, and what the page shows.

The rules are in bill_rules.py, the GST in bill_totals.py, the fields in bill_fields.py. A bill is one with a printed total (lantav_bill_total); any
other purchase invoice stays ERPNext's own, except that the AI may never submit, cancel or delete one, whatever roles its user has."""

import frappe
from frappe.utils import flt, getdate, nowdate

from amv_core.amv_ai_approvals.ai_requests import ai_user
from amv_core.amv_buying import bill_rules as rules
from amv_core.amv_buying.bill_fields import BILL, NEW_ARRIVALS, receiving_place
from amv_core.amv_buying.bill_view import NO_PDF, named_now, view
from amv_core.amv_products.products import hsn_from_bill, parts_by_item, piece_codes, pieces_from_bill
from amv_core.amv_products.rules import newer_pieces, pieces_in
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
	place = receiving_place(doc.company, doc.get("set_warehouse"))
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
	doc.bill_no = " ".join((doc.bill_no or "").split())
	if not (doc.bill_no and doc.bill_date):
		frappe.throw("The bill's number and date are missing.")
	same = frappe.get_all(BILL, filters={"supplier": doc.supplier, "docstatus": ("<", 2), "name": ("!=", doc.name or "")}, fields=["name", "bill_no", "bill_date"])
	for other in (x for x in same if rules.same_number(x.bill_no, doc.bill_no)):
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
	for code, _name, _now, pieces in _new_pieces(doc):
		pieces_from_bill(code, pieces, doc.bill_no)


def _new_pieces(doc):
	"""[(item, name, its piece codes now, those of the bill)] where the bill says something else than AMV Products."""
	now = piece_codes({r.item_code for r in doc.items})
	said = {r.item_code: (r.item_name, pieces_in(r.lantav_packet_codes)) for r in doc.items}
	return [(code, name, now[code], pieces) for code, (name, pieces) in said.items() if code in now and newer_pieces(now[code], pieces)]


def keep_from_ai(doc, method=None, *args):
	if by_ai():
		frappe.throw(f"{doc.name}: the AI may not submit, cancel, delete or rename purchase bills.", title="Not allowed")


# ---------- the page ----------

def _owner_only():
	frappe.only_for("System Manager")
	if by_ai():
		frappe.throw("Only the owner decides here, never the AI.", frappe.PermissionError)


def _waiting(name, modified):
	doc = frappe.get_doc(BILL, name)
	if doc.docstatus or doc.lantav_approval != rules.WAITING:
		frappe.throw(f"Bill {doc.bill_no} does not wait for approval any more.")
	return _unchanged(name, modified)


def _unchanged(name, modified):
	"""The bill as the owner saw it: anything changed meanwhile has to be looked at again."""
	doc = frappe.get_doc(BILL, name)
	if str(doc.modified) != str(modified):
		frappe.throw(f"Bill {doc.bill_no} was changed meanwhile. Reload it and look again.", title="Changed meanwhile")
	return doc


@frappe.whitelist(methods=["POST"])
def approve(name, modified, pay=None):
	"""Books the bill; with pay also its payment. One request: when one of the two fails, Frappe takes back both."""
	_owner_only()
	doc, pay = _waiting(name, modified), frappe.parse_json(pay or None)
	if pay:
		_check_pay(doc, pay)
	doc.submit()
	if pay:
		_pay(doc, pay)


@frappe.whitelist(methods=["POST"])
def pay_bill(name, modified, pay):
	"""A payment for a bill that is booked and still open."""
	_owner_only()
	doc, pay = frappe.get_doc(BILL, name), frappe.parse_json(pay)
	if doc.docstatus != 1 or not is_bill(doc):
		frappe.throw(f"Bill {doc.bill_no} is not booked.")
	_check_pay(doc, pay)
	return _pay(doc, pay)


@frappe.whitelist(methods=["POST"])
def use_advance(name, modified, amount):
	"""How much of the supplier's advance this bill uses; the oldest payment first. ERPNext's own table of advances holds it."""
	_owner_only()
	doc, amount = _unchanged(name, modified), flt(amount, 2)
	if doc.docstatus or not is_bill(doc):
		frappe.throw(f"Bill {doc.bill_no} is no draft any more.")
	advances, older = _advances(doc)
	most = min(flt(doc.lantav_bill_total), max(flt(sum(flt(a.unallocated_amount) for a in advances) - older, 2), 0))
	if amount < 0 or amount > most:
		frappe.throw(f"Up to {rules.inr(most)} of the advance can be used for this bill.", title="Advance")
	doc.allocate_advances_automatically = 0
	doc.set_advances()
	left = amount
	for row in doc.advances:
		row.allocated_amount = min(flt(row.allocated_amount), left)
		left = flt(left - row.allocated_amount, 2)
	if left:
		frappe.throw(f"ERPNext finds only {rules.inr(amount - left)} of the advance for this bill.", title="Advance")
	doc.set("advances", [row for row in doc.advances if row.allocated_amount])
	doc.save()


def _pay_choices(company):
	return {
		"modes": [[m.name, m.type] for m in frappe.get_all("Mode of Payment", filters={"enabled": 1}, fields=["name", "type"], order_by="name", limit_page_length=0)],
		"accounts": [[a.name, a.account_name, a.account_type] for a in frappe.get_all("Account", filters={"company": company, "is_group": 0, "disabled": 0,
		             "account_type": ("in", ["Cash", "Bank"])}, fields=["name", "account_name", "account_type"], order_by="account_name", limit_page_length=0)],
		"today": nowdate(),
	}


def _check_pay(doc, pay):
	_stop(rules.pay_problems(pay, doc.outstanding_amount, _pay_choices(doc.company), doc.posting_date, nowdate()), "Payment not booked")


def _pay(doc, pay):
	"""ERPNext's own Payment Entry against this bill."""
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

	entry = get_payment_entry(BILL, doc.name, party_amount=flt(pay["amount"], 2), bank_account=pay["account"])
	entry.update({"mode_of_payment": pay["mode"], "posting_date": pay["date"], "reference_date": pay["date"], "reference_no": (pay.get("number") or "").strip() or None})
	entry.insert()
	entry.submit()
	return entry.name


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
	advances, older = _advances(doc)
	draft = not doc.docstatus
	may_decide = "System Manager" in frappe.get_roles() and not by_ai()
	items = _items(doc)
	shown = view(doc.as_dict(), named_now([r.as_dict() for r in doc.items], {i.name: i.item_name for i in items}), sum(flt(a.unallocated_amount) for a in advances), older, _hsn_changes(doc) if draft else (),
	             _other_terms(doc) if draft else (), [a.paid_to for a in advances if flt(a.unallocated_amount)], [] if draft else _paid_by(doc), {i.name: i.lantav_colour for i in items}, [x[1:] for x in _new_pieces(doc)] if draft else (), parts_by_item({r.item_code for r in doc.items}))
	return {**shown, "may_decide": may_decide, "modified": str(doc.modified),
	        "pay": _pay_choices(doc.company) if may_decide and doc.docstatus < 2 and shown["foot"]["total"] and (draft or shown["foot"]["to_pay"] > 0) else None}


def _items(doc):
	return frappe.get_all("Item", filters={"name": ("in", [r.item_code for r in doc.items])}, fields=["name", "item_name", "lantav_colour"], limit_page_length=0)


def _advances(doc):
	"""(the supplier's payments with what is left of each, what the older drafts will take of them)"""
	advances = frappe.get_all("Payment Entry", filters={"party_type": "Supplier", "party": doc.supplier, "company": doc.company, "docstatus": 1, "payment_type": "Pay"},
	                          fields=["unallocated_amount", "paid_to"], limit_page_length=0)
	if doc.docstatus:
		return advances, 0
	drafts = frappe.get_all(BILL, filters={"supplier": doc.supplier, "company": doc.company, "docstatus": 0, "lantav_bill_total": (">", 0), "name": ("!=", doc.name)},
	                        fields=["bill_date", "bill_no", "lantav_bill_total", "allocate_advances_automatically", "total_advance"], limit_page_length=0)
	return advances, sum(flt(d.lantav_bill_total if d.allocate_advances_automatically else d.total_advance) for d in drafts
	                     if (str(d.bill_date), d.bill_no) < (str(doc.bill_date), doc.bill_no))


def _paid_by(doc):
	"""The payments made for this bill after it was booked; the advances it used stand in its own table."""
	used = {a.reference_name for a in doc.advances}
	rows = [r for r in frappe.get_all("Payment Entry Reference", filters={"reference_doctype": BILL, "reference_name": doc.name, "docstatus": 1, "parenttype": "Payment Entry"},
	                                  fields=["parent", "allocated_amount"], limit_page_length=0) if r.parent not in used]
	account = dict(frappe.get_all("Payment Entry", filters={"name": ("in", [r.parent for r in rows] or [""])}, fields=["name", "paid_from"], as_list=True, limit_page_length=0))
	paid = {}
	for r in rows:
		paid[r.parent] = flt(paid.get(r.parent, 0) + flt(r.allocated_amount), 2)
	return [{"name": name, "account": account.get(name), "amount": amount} for name, amount in sorted(paid.items())]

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
