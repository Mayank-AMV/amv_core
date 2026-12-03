"""0.4.0 wave 3: the Partnership Deed record - the one place for profit / loss shares, interest on capital and remuneration,
with the dates each deed is valid for (a new deed never changes an earlier year's split).

Law (AI CA ruling 3 Dec 2026, proposal Part 3): Indian Partnership Act 1932 s.13 - interest on capital only if the deed allows it
and only out of profits; Income-tax Act 2025 s.35(e) (was 40(b) of the 1961 Act) - interest deductible up to 12 % simple a year,
remuneration only to a working partner, by the amount or method the deed states, within the book-profit limit."""

import frappe
from frappe.utils import flt, getdate

LEGAL_INTEREST_CAP = 12.0
SHARE_TOLERANCE = 0.01
REMUNERATION_METHODS = ("None", "Fixed per month", "Legal maximum", "Lower of fixed and legal maximum")


def deed_problems(rows, interest_rate, interest_cap):
	"""Everything wrong with a deed's terms, as a list of sentences (empty = fine). rows: dicts with partner, profit_share,
	loss_share, working_partner, remuneration_method, monthly_amount. Pure function (tests/test_deed.py)."""
	problems = []
	if not rows:
		return ["Add the partners and their shares."]
	cap, rate = flt(interest_cap), flt(interest_rate)
	if cap < 0 or cap > LEGAL_INTEREST_CAP:
		problems.append(f"The deed's interest ceiling must be between 0 and {LEGAL_INTEREST_CAP:g} % (Income-tax Act 2025 s.35(e)).")
	if rate < 0 or rate > cap:
		problems.append(f"The interest rate used ({rate:g} %) must be between 0 and the deed's ceiling ({cap:g} %).")
	seen = set()
	for r in rows:
		if r.get("partner") in seen:
			problems.append(f"{r.get('partner')} is listed twice.")
		seen.add(r.get("partner"))
		method = r.get("remuneration_method") or "None"
		if method != "None" and not r.get("working_partner"):
			problems.append(f"{r.get('partner')}: remuneration is allowed only to a working partner (s.35(e)).")
		if method in ("Fixed per month", "Lower of fixed and legal maximum") and flt(r.get("monthly_amount")) <= 0:
			problems.append(f"{r.get('partner')}: enter the monthly remuneration the deed states.")
		for key in ("profit_share", "loss_share"):
			if flt(r.get(key)) < 0 or flt(r.get(key)) > 100:
				problems.append(f"{r.get('partner')}: {key.replace('_', ' ')} must be between 0 and 100 %.")
	for key, label in (("profit_share", "Profit"), ("loss_share", "Loss")):
		total = flt(sum(flt(r.get(key)) for r in rows), 4)
		if abs(total - 100) > SHARE_TOLERANCE:
			problems.append(f"{label} shares add up to {total:g} %, not 100 %.")
	return problems


def periods_overlap(a_from, a_to, b_from, b_to):
	"""True when [a_from, a_to] and [b_from, b_to] share a day; an empty end = still open. Pure function."""
	far = getdate("9999-12-31")
	a_to, b_to = getdate(a_to) if a_to else far, getdate(b_to) if b_to else far
	return getdate(a_from) <= b_to and getdate(b_from) <= a_to


def check_no_overlap(doctype, doc, from_field, to_field, what):
	"""Refuse when another SUBMITTED doc of the same company covers any of the same days."""
	others = frappe.get_all(
		doctype,
		filters={"company": doc.company, "docstatus": 1, "name": ["!=", doc.name or ""]},
		fields=["name", from_field, to_field],
	)
	for o in others:
		if o.get(from_field) and periods_overlap(doc.get(from_field), doc.get(to_field), o.get(from_field), o.get(to_field)):
			frappe.throw(
				f"{what} {o.name} already covers {o.get(from_field)} to {o.get(to_field) or 'open'} - the same days cannot be "
				f"covered twice. Cancel it, or choose dates after it."
			)


def get_deed_for_period(company, from_date, to_date):
	"""The submitted deed valid for the WHOLE period. A period that crosses from one deed to another must be split."""
	deeds = frappe.get_all(
		"Partnership Deed",
		filters={"company": company, "docstatus": 1},
		fields=["name", "valid_from", "valid_to"],
		order_by="valid_from",
	)
	far = getdate("9999-12-31")
	for d in deeds:
		if getdate(d.valid_from) <= getdate(from_date) and getdate(to_date) <= (getdate(d.valid_to) if d.valid_to else far):
			return frappe.get_doc("Partnership Deed", d.name)
	touching = [d for d in deeds if periods_overlap(from_date, to_date, d.valid_from, d.valid_to)]
	if touching:
		frappe.throw(
			f"{from_date} to {to_date} crosses from one Partnership Deed to another ("
			+ ", ".join(f"{d.name} from {d.valid_from}" for d in touching)
			+ "). Make one entry per deed period."
		)
	frappe.throw(
		f"No submitted Partnership Deed of {company} covers {from_date} to {to_date}. Make the Partnership Deed record first "
		"(AMV Capital > Partnership Deed) - shares, interest and remuneration come from it."
	)
