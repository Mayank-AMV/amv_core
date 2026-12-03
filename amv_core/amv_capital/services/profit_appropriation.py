"""Profit Appropriation - shares the year's profit OR LOSS among the partners after the year is closed.

0.4.0 wave 3 (AI CA booking ruling 3 Dec 2026): interest on capital and remuneration are no longer taken here - they are booked
as expenses BEFORE the year is closed (Partner Interest and Remuneration). This document has a From / To period, takes the shares
from the Partnership Deed valid for that period (profit shares for a profit, loss shares for a loss), and refuses a period that
was already shared. Old entries (made before 0.4.0, without a period) keep their figures; cancelling one reverses what it posted."""

import frappe
from frappe.utils import flt, getdate

from amv_core.accounting.balance import get_normal_balance
from amv_core.accounting.posting import cancel_entries, post_entries
from amv_core.amv_capital.services.deed import check_no_overlap, get_deed_for_period


def calculate_profit_appropriation(doc):
	"""Fill every figure from the server's own data. Runs on Calculate AND in validate(), so what is submitted is never a
	stale or caller-supplied figure."""
	_validate_inputs(doc)
	deed = get_deed_for_period(doc.company, doc.from_date, doc.to_date)
	doc.partnership_deed = deed.name
	_load_partners(doc, deed)
	_calculate_profit_share(doc)
	_calculate_partner_appropriation(doc)
	_update_summary(doc)


def get_account_entries(doc):
	"""Profit: debit the source (reserves) and credit each partner's current account. Loss: the other way round.
	Works for old entries too (their figures are all plus)."""
	total = flt(doc.total_profit_appropriated)
	entries = [{"account": doc.source_account, "debit": total} if total >= 0 else {"account": doc.source_account, "credit": -total}]
	for row in doc.partner_appropriation:
		amt = flt(row.total_allocation)
		entries.append({"account": row.current_account, "credit": amt} if amt >= 0 else {"account": row.current_account, "debit": -amt})
	return entries


def create_profit_appropriation(doc):
	post_entries(doc, get_account_entries(doc))


def cancel_profit_appropriation(doc):
	cancel_entries(doc, get_account_entries(doc))


def split_by_percent(amount, percents, precision=2):
	"""Split amount (plus or minus) by the percentages; the last share takes the rounding rest so the parts add up exactly.

	Pure function (no database) - tested in tests/test_calculations.py.
	"""
	amount = flt(amount, precision)
	shares, allocated = [], 0
	for i, pct in enumerate(percents):
		if i == len(percents) - 1:
			share = flt(amount - allocated, precision)
		else:
			share = flt(amount * flt(pct) / 100, precision)
			allocated = flt(allocated + share, precision)
		shares.append(share)
	return shares


def interest_on_capital(capital_balance, rate, precision=2):
	"""Kept for old callers / tests: simple interest for a full year on one balance (0.4.0 counts by days instead -
	services/partner_charges.py)."""
	return flt(max(flt(capital_balance), 0) * flt(rate) / 100, precision)


def amount_problem(amount, available):
	"""Profit or loss to share must have the same sign as the source account's balance and not be bigger. Pure function."""
	amount, available = flt(amount), flt(available)
	if not amount:
		return None
	if (amount > 0) != (available > 0):
		return (
			f"Amount to Appropriate ({amount}) and the Available Balance ({available}) must both be a profit (plus) or both a "
			"loss (minus)."
		)
	if abs(amount) > abs(available):
		return f"Amount to Appropriate ({amount}) cannot be more than the Available Balance ({available})."
	return None


def _validate_inputs(doc):
	if not doc.company:
		frappe.throw("Company is required.")
	if not doc.source_account:
		frappe.throw("Source Account is required.")
	if not doc.from_date or not doc.to_date:
		frappe.throw("From Date and To Date are required (the period whose profit or loss is shared).")
	if getdate(doc.to_date) < getdate(doc.from_date):
		frappe.throw("To Date cannot be before From Date.")
	# the period first: a second entry for the same days gets that reason, not a balance message (sandbox check A4, 3 Dec)
	check_no_overlap(doc.doctype, doc, "from_date", "to_date", "Profit Appropriation")
	if doc.amount_to_appropriate is None:
		frappe.throw("Amount to Appropriate is required.")

	src_company = frappe.db.get_value("Account", doc.source_account, "company")
	if src_company != doc.company:
		frappe.throw(f"Source Account {doc.source_account} does not belong to company {doc.company}.")

	# the server reads the balance itself, at the posting date
	doc.available_balance = get_normal_balance(doc.source_account, doc.company, doc.posting_date)
	problem = amount_problem(doc.amount_to_appropriate, doc.available_balance)
	if problem:
		frappe.throw(problem)
	doc.interest_on_capital_rate_percentage = 0  # interest is an expense since 0.4.0 (Partner Interest and Remuneration)


def _load_partners(doc, deed):
	loss = flt(doc.amount_to_appropriate) < 0
	doc.set("interest_allocation", [])
	doc.set("profit_sharing", [])
	doc.set("partner_appropriation", [])
	for row in deed.partners:
		current_account = frappe.db.get_value("Partner", row.partner, "current_account")
		if not current_account:
			frappe.throw(f"Current Account is not configured for Partner '{row.partner}'.")
		doc.append(
			"profit_sharing",
			{"partner": row.partner, "profit_share_percentage": row.loss_share if loss else row.profit_share, "profit_share": 0},
		)
		doc.append(
			"partner_appropriation",
			{"partner": row.partner, "current_account": current_account, "interest_on_capital": 0, "profit_share": 0, "total_allocation": 0},
		)


def _calculate_profit_share(doc):
	doc.total_interest_on_capital = 0
	doc.remaining_profit = flt(doc.amount_to_appropriate, 2)
	shares = split_by_percent(doc.remaining_profit, [row.profit_share_percentage for row in doc.profit_sharing])
	for row, share in zip(doc.profit_sharing, shares, strict=True):
		row.profit_share = share


def _calculate_partner_appropriation(doc):
	profit_map = {row.partner: row.profit_share for row in doc.profit_sharing}
	for row in doc.partner_appropriation:
		row.interest_on_capital = 0
		row.profit_share = profit_map.get(row.partner, 0)
		row.total_allocation = flt(row.profit_share, 2)


def _update_summary(doc):
	doc.total_profit_shared = flt(sum(flt(row.profit_share) for row in doc.profit_sharing), 2)
	doc.total_interest_allocated = 0
	doc.total_profit_appropriated = flt(doc.total_profit_shared, 2)
