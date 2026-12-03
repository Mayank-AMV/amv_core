import frappe
from frappe.utils import flt

from amv_core.accounting.balance import get_normal_balance
from amv_core.accounting.posting import cancel_entries, post_entries
from amv_core.amv_capital.validation.partner import check_shares_total_100


def calculate_profit_appropriation(doc):
	"""Fill every figure from the server's own data. Runs on Calculate AND in validate(), so what is submitted is never a
	stale or caller-supplied figure (0.3.0: the old code trusted the browser's 'available balance')."""
	_validate_inputs(doc)
	_load_partners(doc)
	_calculate_interest(doc)
	_validate_interest_limit(doc)
	_calculate_profit_share(doc)
	_calculate_partner_appropriation(doc)
	_update_summary(doc)


def get_account_entries(doc):
	entries = [{"account": doc.source_account, "debit": doc.total_profit_appropriated}]
	for row in doc.partner_appropriation:
		entries.append({"account": row.current_account, "credit": row.total_allocation})
	return entries


def create_profit_appropriation(doc):
	post_entries(doc, get_account_entries(doc))


def cancel_profit_appropriation(doc):
	cancel_entries(doc, get_account_entries(doc))


def split_by_percent(amount, percents, precision=2):
	"""Split amount by the percentages; the last share takes the rounding rest so the parts add up exactly.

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
	"""Simple interest for the period on the capital balance; a capital in minus earns nothing (never negative)."""
	return flt(max(flt(capital_balance), 0) * flt(rate) / 100, precision)


def _validate_inputs(doc):
	if not doc.company:
		frappe.throw("Company is required.")
	if not doc.source_account:
		frappe.throw("Source Account is required.")
	if doc.amount_to_appropriate is None:
		frappe.throw("Amount to Appropriate is required.")
	if flt(doc.amount_to_appropriate) < 0:
		frappe.throw("Amount to Appropriate cannot be negative.")

	src_company = frappe.db.get_value("Account", doc.source_account, "company")
	if src_company != doc.company:
		frappe.throw(f"Source Account {doc.source_account} does not belong to company {doc.company}.")

	# the server reads the balance itself, at the posting date
	doc.available_balance = get_normal_balance(doc.source_account, doc.company, doc.posting_date)
	if flt(doc.amount_to_appropriate) > flt(doc.available_balance):
		frappe.throw(
			f"Amount to Appropriate ({flt(doc.amount_to_appropriate)}) cannot exceed the Available Balance "
			f"of {doc.source_account} ({flt(doc.available_balance)})."
		)

	if doc.interest_on_capital_rate_percentage is None:
		frappe.throw("Interest on Capital Rate is required.")
	if flt(doc.interest_on_capital_rate_percentage) < 0:
		frappe.throw("Interest on Capital Rate cannot be negative.")


def _load_partners(doc):
	partners = frappe.get_all(
		"Partner",
		filters={"company": doc.company, "status": "Active"},
		fields=["name", "partner_name", "capital_account", "current_account", "profit_share_percentage"],
		order_by="partner_name",
	)
	if not partners:
		frappe.throw("No active partners found for the selected company.")
	check_shares_total_100(partners)

	doc.set("interest_allocation", [])
	doc.set("profit_sharing", [])
	doc.set("partner_appropriation", [])

	for partner in partners:
		if not partner.capital_account:
			frappe.throw(f"Capital Account is not configured for Partner '{partner.partner_name}'.")
		if not partner.current_account:
			frappe.throw(f"Current Account is not configured for Partner '{partner.partner_name}'.")

		capital_balance = get_normal_balance(partner.capital_account, doc.company, doc.posting_date)

		doc.append(
			"interest_allocation",
			{
				"partner": partner.name,
				"capital_account": partner.capital_account,
				"capital_balance": capital_balance,
				"interest_rate": doc.interest_on_capital_rate_percentage,
				"interest_on_capital": 0,
			},
		)
		doc.append(
			"profit_sharing",
			{"partner": partner.name, "profit_share_percentage": partner.profit_share_percentage, "profit_share": 0},
		)
		doc.append(
			"partner_appropriation",
			{
				"partner": partner.name,
				"current_account": partner.current_account,
				"interest_on_capital": 0,
				"profit_share": 0,
				"total_allocation": 0,
			},
		)


def _calculate_interest(doc):
	total_interest = 0
	for row in doc.interest_allocation:
		row.interest_on_capital = interest_on_capital(row.capital_balance, row.interest_rate)
		total_interest += row.interest_on_capital
	doc.total_interest_on_capital = flt(total_interest, 2)


def _validate_interest_limit(doc):
	if flt(doc.total_interest_on_capital) > flt(doc.amount_to_appropriate):
		frappe.throw(
			(
				"Total Interest on Capital ({0}) exceeds the Amount to Appropriate ({1}).<br><br>"
				"Either:<br>"
				"- Reduce the Interest on Capital Rate, or<br>"
				"- Set the Interest on Capital Rate to 0% if you only want to distribute profit."
			).format(
				frappe.format_value(doc.total_interest_on_capital, {"fieldtype": "Currency"}),
				frappe.format_value(doc.amount_to_appropriate, {"fieldtype": "Currency"}),
			),
			title="Interest exceeds Amount to Appropriate",
		)


def _calculate_profit_share(doc):
	doc.remaining_profit = flt(flt(doc.amount_to_appropriate) - flt(doc.total_interest_on_capital), 2)
	shares = split_by_percent(doc.remaining_profit, [row.profit_share_percentage for row in doc.profit_sharing])
	for row, share in zip(doc.profit_sharing, shares, strict=True):
		row.profit_share = share


def _calculate_partner_appropriation(doc):
	interest_map = {row.partner: row.interest_on_capital for row in doc.interest_allocation}
	profit_map = {row.partner: row.profit_share for row in doc.profit_sharing}
	for row in doc.partner_appropriation:
		row.interest_on_capital = interest_map.get(row.partner, 0)
		row.profit_share = profit_map.get(row.partner, 0)
		row.total_allocation = flt(flt(row.interest_on_capital) + flt(row.profit_share), 2)


def _update_summary(doc):
	doc.total_profit_shared = flt(sum(flt(row.profit_share) for row in doc.profit_sharing), 2)
	doc.total_interest_allocated = flt(sum(flt(row.interest_on_capital) for row in doc.interest_allocation), 2)
	doc.total_profit_appropriated = flt(doc.total_interest_allocated + doc.total_profit_shared, 2)
