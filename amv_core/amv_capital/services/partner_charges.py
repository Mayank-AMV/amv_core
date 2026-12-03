"""0.4.0 wave 3: interest on capital + partners' remuneration, booked as EXPENSES before the year is closed, credited to each
partner's current account minus TDS (AI CA booking ruling 3 Dec 2026, proposal Part 3).

- interest: simple, by days, on each partner's CAPITAL account balance day by day (money brought in on 21 Oct earns from 21 Oct),
  at the deed's rate; a capital in minus earns nothing; if the deed says "only out of profit" (Partnership Act s.13) the total
  is cut down to the period's profit (none in a loss year), each partner in proportion.
- remuneration: only working partners, by the deed's method; the legal maximum is Income-tax Act 2025 s.35(e) (same slabs as old
  40(b)(v)): on the first 6,00,000 of book profit or a loss - 3,00,000 or 90 % of book profit, whichever is more; on the rest 60 %.
- TDS: s.393(3) (was 194T) - 10 % once a partner's interest + remuneration in the financial year passes 20,000.

The figures are pure functions (tests/test_deed.py); calculate_partner_charges reads the books and fills the document."""

import frappe
from frappe.utils import add_days, date_diff, flt, getdate

from amv_core.accounting.balance import get_normal_balance
from amv_core.amv_capital.services.deed import check_no_overlap, get_deed_for_period

DAYS_IN_YEAR = 365
TDS_RATE = 10.0
TDS_THRESHOLD = 20000.0


# ---------- pure functions ----------
def capital_days(opening, movements, from_date, to_date):
	"""Sum of (capital balance x days) over the period, counting only days the balance is above zero.
	movements: [(date, amount)] in the account's normal sign; a movement counts from its own date."""
	from_date, to_date = getdate(from_date), getdate(to_date)
	total, balance, day = 0.0, flt(opening), from_date
	for when, amount in sorted(((getdate(d), flt(a)) for d, a in movements), key=lambda x: x[0]):
		if when > to_date:
			break
		if when > day:
			total += max(balance, 0) * date_diff(when, day)
			day = when
		balance += amount
	total += max(balance, 0) * (date_diff(to_date, day) + 1)
	return flt(total, 2)


def interest_from_capital_days(cap_days, rate):
	return flt(flt(cap_days) * flt(rate) / 100 / DAYS_IN_YEAR, 2)


def cap_to_profit(amounts, profit):
	"""Cut the amounts down so they add up to at most the profit (never below zero), keeping their proportions; the last
	non-zero amount takes the rounding rest."""
	total = flt(sum(flt(a) for a in amounts), 2)
	limit = max(flt(profit, 2), 0)
	if total <= limit:
		return [flt(a, 2) for a in amounts]
	out, given = [], 0.0
	last = max((i for i, a in enumerate(amounts) if flt(a)), default=-1)
	for i, a in enumerate(amounts):
		if i == last:
			out.append(flt(limit - given, 2))
		else:
			part = flt(flt(a) * limit / total, 2) if total else 0
			given = flt(given + part, 2)
			out.append(part)
	return out


def legal_max_remuneration(book_profit, months=12):
	"""s.35(e) limit for the whole firm, for `months` of a year (pro rata)."""
	bp = flt(book_profit)
	if bp <= 600000:
		yearly = max(300000.0, 0.9 * bp)
	else:
		yearly = 540000.0 + 0.6 * (bp - 600000)
	return flt(yearly * flt(months) / 12, 2)


def months_in_period(from_date, to_date):
	"""Calendar months the period touches (1 Apr - 31 Mar = 12)."""
	f, t = getdate(from_date), getdate(to_date)
	return (t.year - f.year) * 12 + (t.month - f.month) + 1


def remuneration_for(method, monthly_amount, months, legal_share):
	method = method or "None"
	fixed = flt(flt(monthly_amount) * months, 2)
	if method == "Fixed per month":
		return fixed
	if method == "Legal maximum":
		return flt(legal_share, 2)
	if method == "Lower of fixed and legal maximum":
		return flt(min(fixed, flt(legal_share)), 2)
	return 0.0


def tds_due(gross_now, gross_before_in_year, tds_before_in_year):
	"""TDS on this credit: once the year's total passes 20,000, 10 % of the whole year's total less TDS already deducted;
	rounded to the rupee."""
	year_total = flt(gross_now) + flt(gross_before_in_year)
	if year_total <= TDS_THRESHOLD:
		return 0.0
	return max(float(round(year_total * TDS_RATE / 100)) - flt(tds_before_in_year), 0.0)


# ---------- reading the books ----------
def _capital_movements(account, company, from_date, to_date):
	rows = frappe.get_all(
		"GL Entry",
		filters={"account": account, "company": company, "is_cancelled": 0, "posting_date": ["between", [from_date, to_date]]},
		fields=["posting_date", "debit", "credit"],
	)
	return [(r.posting_date, flt(r.credit) - flt(r.debit)) for r in rows]  # capital is credit-normal


def profit_for_period(company, from_date, to_date):
	"""Income less expenses booked in the period, before the year-closing entry (Period Closing Voucher left out)."""
	r = frappe.db.sql(
		"""select coalesce(sum(case when a.root_type = 'Income' then g.credit - g.debit else 0 end), 0)
		        - coalesce(sum(case when a.root_type = 'Expense' then g.debit - g.credit else 0 end), 0)
		   from `tabGL Entry` g join `tabAccount` a on a.name = g.account
		   where g.company = %s and g.is_cancelled = 0 and g.posting_date between %s and %s
		     and g.voucher_type != 'Period Closing Voucher'""",
		(company, from_date, to_date),
	)
	return flt(r[0][0] if r else 0, 2)


def _year_so_far(partner, company, posting_date, exclude):
	"""Gross + TDS already credited to the partner in earlier submitted entries of the same financial year."""
	from erpnext.accounts.utils import get_fiscal_year

	_, fy_start, fy_end = get_fiscal_year(posting_date, company=company)[:3]
	r = frappe.db.sql(
		"""select coalesce(sum(d.gross), 0), coalesce(sum(d.tds), 0)
		   from `tabPartner Charge Detail` d join `tabPartner Interest and Remuneration` p on p.name = d.parent
		   where p.docstatus = 1 and p.company = %s and d.partner = %s and p.posting_date between %s and %s and p.name != %s""",
		(company, partner, fy_start, fy_end, exclude or ""),
	)
	return flt(r[0][0]), flt(r[0][1])


# ---------- the document ----------
def calculate_partner_charges(doc):
	if not (doc.company and doc.from_date and doc.to_date and doc.posting_date):
		frappe.throw("Company, From Date, To Date and Posting Date are required.")
	if getdate(doc.to_date) < getdate(doc.from_date):
		frappe.throw("To Date cannot be before From Date.")
	check_no_overlap(doc.doctype, doc, "from_date", "to_date", "Partner Interest and Remuneration")
	deed = get_deed_for_period(doc.company, doc.from_date, doc.to_date)
	doc.partnership_deed = deed.name
	doc.interest_rate = deed.interest_rate
	doc.profit_before_partner_charges = profit_for_period(doc.company, doc.from_date, doc.to_date)

	partners = []
	for row in deed.partners:
		p = frappe.db.get_value("Partner", row.partner, ["capital_account", "current_account"], as_dict=True)
		if not p or not p.capital_account or not p.current_account:
			frappe.throw(f"Partner {row.partner} has no capital / current account.")
		opening = get_normal_balance(p.capital_account, doc.company, add_days(doc.from_date, -1))
		cd = capital_days(opening, _capital_movements(p.capital_account, doc.company, doc.from_date, doc.to_date), doc.from_date, doc.to_date)
		partners.append(dict(row=row, acc=p, capital_days=cd, interest=interest_from_capital_days(cd, deed.interest_rate)))

	interests = [x["interest"] for x in partners]
	if deed.interest_only_out_of_profit:
		interests = cap_to_profit(interests, doc.profit_before_partner_charges)
	total_interest = flt(sum(interests), 2)

	months = months_in_period(doc.from_date, doc.to_date)
	book_profit = flt(doc.profit_before_partner_charges) - total_interest
	needs_legal = [x for x in partners if (x["row"].remuneration_method or "None") in ("Legal maximum", "Lower of fixed and legal maximum")]
	legal_share = flt(legal_max_remuneration(book_profit, months) / len(needs_legal), 2) if needs_legal else 0
	doc.legal_max_remuneration = legal_max_remuneration(book_profit, months)

	doc.set("details", [])
	for x, interest in zip(partners, interests, strict=True):
		r = x["row"]
		rem = remuneration_for(r.remuneration_method, r.monthly_amount, months, legal_share) if r.working_partner else 0
		gross = flt(interest + rem, 2)
		before, tds_before = _year_so_far(r.partner, doc.company, doc.posting_date, doc.name)
		tds = tds_due(gross, before, tds_before) if gross else 0
		doc.append(
			"details",
			{
				"partner": r.partner,
				"capital_account": x["acc"].capital_account,
				"current_account": x["acc"].current_account,
				"capital_days": x["capital_days"],
				"interest": interest,
				"remuneration": rem,
				"gross": gross,
				"tds": tds,
				"net": flt(gross - tds, 2),
			},
		)
	doc.total_interest = flt(sum(flt(d.interest) for d in doc.details), 2)
	doc.total_remuneration = flt(sum(flt(d.remuneration) for d in doc.details), 2)
	doc.total_tds = flt(sum(flt(d.tds) for d in doc.details), 2)
	doc.total_net = flt(sum(flt(d.net) for d in doc.details), 2)


def journal_rows(doc):
	rows = []
	if flt(doc.total_interest):
		rows.append({"account": doc.interest_expense_account, "debit": doc.total_interest})
	if flt(doc.total_remuneration):
		rows.append({"account": doc.remuneration_expense_account, "debit": doc.total_remuneration})
	for d in doc.details:
		if flt(d.net):
			rows.append({"account": d.current_account, "credit": d.net})
	if flt(doc.total_tds):
		rows.append({"account": doc.tds_account, "credit": doc.total_tds})
	return rows
