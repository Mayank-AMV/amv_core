# Copyright (c) 2026, AMV LIVING and contributors
# For license information, please see license.txt
"""0.4.0 wave 4: Partners Capital Statement - the year-end page the CA needs for the firm's return (ITR-5) and tax audit.
One column per partner + total; the Capital accounts and the Current accounts from opening to closing, every movement read
from the ledger and named by the entry behind it (Capital Contribution, Drawings, Partner Interest and Remuneration, Profit
Appropriation, capital / current transfer); anything else shows as "Other entries", so the closing always equals the ledger."""

import frappe
from frappe.utils import add_days, flt

from amv_core.accounting.balance import get_normal_balance

CAPITAL_LINES = [
	("cap_open", "Opening balance"),
	("cap_in", "Capital brought in"),
	("cap_drawn", "Less drawings from capital"),
	("cap_transfer", "Transfers from / to current account"),
	("cap_other", "Other entries"),
	("cap_close", "Closing capital"),
]
CURRENT_LINES = [
	("cur_open", "Opening balance"),
	("cur_interest", "Interest on capital"),
	("cur_remuneration", "Remuneration"),
	("cur_tds", "Less TDS (s.393(3))"),
	("cur_share", "Share of profit / (loss)"),
	("cur_drawn", "Less drawings"),
	("cur_transfer", "Transfers to / from capital account"),
	("cur_other", "Other entries"),
	("cur_close", "Closing current account"),
]


def classify(kind, amount, source):
	"""Which statement line a ledger amount belongs to. kind = "cap" / "cur"; amount in the account's normal sign (plus = the firm
	owes the partner more); source = what made the entry. Pure function (tests/test_deed.py)."""
	if source == "transfer":
		return f"{kind}_transfer"
	if source == "contribution":
		return f"{kind}_in"
	if source == "drawings":
		return f"{kind}_drawn"
	if source == "appropriation" and kind == "cur":
		return "cur_share"
	return f"{kind}_other"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	for f in ("company", "from_date", "to_date"):
		if not filters.get(f):
			frappe.throw(f"{f.replace('_', ' ').title()} is required.")
	partners = _partners(filters)
	columns = [{"fieldname": "line", "label": "", "fieldtype": "Data", "width": 280}]
	for p in partners:
		columns.append({"fieldname": p.key, "label": p.name, "fieldtype": "Currency", "width": 150})
	columns.append({"fieldname": "total", "label": "Total", "fieldtype": "Currency", "width": 150})

	src = _sources(filters)
	figures = {p.key: _figures(p, filters, src) for p in partners}
	data = [_heading("Capital accounts")]
	data += [_row(key, label, partners, figures, "cap") for key, label in CAPITAL_LINES]
	data += [{}, _heading("Current accounts")]
	data += [_row(key, label, partners, figures, "cur") for key, label in CURRENT_LINES]
	total = {"line": "Total due to partner (brackets = the partner owes the firm)", "bold": 1}
	for p in partners:
		total[p.key] = flt(figures[p.key]["cap_close"] + figures[p.key]["cur_close"], 2)
	total["total"] = flt(sum(total[p.key] for p in partners), 2)
	data += [{}, total]
	return columns, data


def _heading(text):
	return {"line": text, "bold": 1, "heading": 1}


def _row(key, label, partners, figures, kind):
	row = {"line": label, "key": key, "kind": kind}
	if key.endswith("_close"):
		row["bold"] = 1
	for p in partners:
		row[p.key] = figures[p.key].get(key, 0)
		row[f"{p.key}_account"] = p.capital_account if kind == "cap" else p.current_account
	row["total"] = flt(sum(row[p.key] for p in partners), 2)
	return row


def _partners(filters):
	names = []
	deed = frappe.get_all(
		"Partnership Deed",
		filters={"company": filters.company, "docstatus": 1, "valid_from": ["<=", filters.to_date]},
		order_by="valid_from desc",
		limit=1,
		pluck="name",
	)
	if deed:
		names = [r.partner for r in frappe.get_doc("Partnership Deed", deed[0]).partners]
	for n in frappe.get_all("Partner", filters={"company": filters.company}, order_by="partner_name", pluck="name"):
		if n not in names:
			names.append(n)
	out = []
	for i, n in enumerate(names):
		p = frappe.db.get_value("Partner", n, ["name", "capital_account", "current_account", "status"], as_dict=True)
		if not p.capital_account or not p.current_account:
			continue
		p.key = f"p{i}"
		out.append(p)
	# a partner with nothing in either account in or before the period is left out (e.g. test records)
	return [p for p in out if p.status == "Active" or _has_entries(p, filters)]


def _has_entries(p, filters):
	return bool(
		frappe.db.exists(
			"GL Entry",
			{"account": ["in", [p.capital_account, p.current_account]], "is_cancelled": 0, "posting_date": ["<=", filters.to_date]},
		)
	)


def _sources(filters):
	"""Journal Entry -> what made it."""
	src = {}
	for dt, kind in (("Capital Contribution", "contribution"), ("Drawings", "drawings")):
		for je in frappe.get_all(dt, filters={"docstatus": 1, "company": filters.company, "journal_entry": ["is", "set"]}, pluck="journal_entry"):
			src[je] = kind
	for r in frappe.get_all(
		"Partner Interest and Remuneration",
		filters={"docstatus": 1, "company": filters.company},
		fields=["name", "journal_entry"],
	):
		if r.journal_entry:
			src[r.journal_entry] = ("charges", r.name)
	return src


def _figures(p, filters, src):
	f = {k: 0.0 for k, _ in CAPITAL_LINES + CURRENT_LINES}
	before = add_days(filters.from_date, -1)
	f["cap_open"] = flt(get_normal_balance(p.capital_account, filters.company, before), 2)
	f["cur_open"] = flt(get_normal_balance(p.current_account, filters.company, before), 2)
	lines = frappe.get_all(
		"GL Entry",
		filters={
			"account": ["in", [p.capital_account, p.current_account]],
			"is_cancelled": 0,
			"company": filters.company,
			"posting_date": ["between", [filters.from_date, filters.to_date]],
		},
		fields=["account", "voucher_type", "voucher_no", "debit", "credit"],
	)
	vouchers = {}
	for g in lines:
		vouchers.setdefault(g.voucher_no, set()).add(g.account)
	charges_done = set()
	for g in lines:
		kind = "cap" if g.account == p.capital_account else "cur"
		amount = flt(g.credit) - flt(g.debit)  # partner accounts are credit-normal
		s = src.get(g.voucher_no)
		if isinstance(s, tuple) and kind == "cur":
			if g.voucher_no not in charges_done:  # split the net credit into interest, remuneration and TDS from the entry
				charges_done.add(g.voucher_no)
				d = frappe.db.get_value(
					"Partner Charge Detail", {"parent": s[1], "partner": p.name}, ["interest", "remuneration", "tds"], as_dict=True
				)
				if d:
					f["cur_interest"] += flt(d.interest)
					f["cur_remuneration"] += flt(d.remuneration)
					f["cur_tds"] -= flt(d.tds)
					amount -= flt(d.interest) + flt(d.remuneration) - flt(d.tds)
			if abs(amount) >= 0.005:
				f["cur_other"] += amount
			continue
		if g.voucher_type == "Profit Appropriation":
			source = "appropriation"
		elif g.voucher_type == "Capital Contribution":  # entries made before 0.4.0 posted their own lines
			source = "contribution"
		elif g.voucher_type == "Drawings":
			source = "drawings"
		elif vouchers.get(g.voucher_no, set()) >= {p.capital_account, p.current_account}:
			source = "transfer"
		else:
			source = s if isinstance(s, str) else None
		f[classify(kind, amount, source)] += amount
	f["cap_close"] = f["cap_open"] + sum(f[k] for k, _ in CAPITAL_LINES[1:-1])
	f["cur_close"] = f["cur_open"] + sum(f[k] for k, _ in CURRENT_LINES[1:-1])
	return {k: flt(v, 2) for k, v in f.items()}
