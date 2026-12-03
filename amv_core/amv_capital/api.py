"""Server functions the AMV Capital forms call.

0.3.0: every function checks the caller's rights first (before, any logged-in user could read any account's balance) and the
lists are limited to the chosen company. frappe.get_list applies the user's rights; frappe.get_all does not.
"""

import frappe

from amv_core.accounting.balance import get_normal_balance


def _partner_accounts_of(company=None):
	filters = {"company": company} if company else {}
	partners = frappe.get_list("Partner", filters=filters, fields=["capital_account", "current_account"])
	accounts = []
	for p in partners:
		accounts += [a for a in (p.capital_account, p.current_account) if a]
	return accounts


@frappe.whitelist()
def get_all_partner_accounts(company=None):
	frappe.has_permission("Partner", "read", throw=True)
	return _partner_accounts_of(company)


@frappe.whitelist()
def get_partner_accounts(partner):
	doc = frappe.get_doc("Partner", partner)
	doc.check_permission("read")
	return {"capital_account": doc.capital_account, "current_account": doc.current_account}


@frappe.whitelist()
def get_partner_by_account(account):
	frappe.has_permission("Partner", "read", throw=True)
	for field in ("capital_account", "current_account"):
		found = frappe.get_list("Partner", filters={field: account}, pluck="name", limit=1)
		if found:
			return found[0]
	return None


@frappe.whitelist()
def get_payment_accounts(company=None):
	filters = {"account_type": ["in", ["Bank", "Cash"]], "is_group": 0, "disabled": 0}
	if company:
		filters["company"] = company
	return frappe.get_list("Account", filters=filters, pluck="name")


def get_profit_source_accounts(company):
	"""Ledger accounts under the company's 'Capital Account' group, except the partners' own accounts."""
	if not company:
		frappe.throw("Company is required.")
	frappe.has_permission("Account", "read", throw=True)

	partner_accounts = set(frappe.get_all("Partner", filters={"company": company}, pluck="capital_account"))
	partner_accounts |= set(frappe.get_all("Partner", filters={"company": company}, pluck="current_account"))

	capital_group = frappe.db.get_value(
		"Account",
		{"company": company, "account_name": "Capital Account", "is_group": 1},
		["lft", "rgt"],
		as_dict=True,
	)
	if not capital_group:
		frappe.throw(f"Capital Account not found for company {company}")

	accounts = frappe.get_list(
		"Account",
		filters={
			"company": company,
			"disabled": 0,
			"is_group": 0,
			"lft": [">", capital_group.lft],
			"rgt": ["<", capital_group.rgt],
		},
		fields=["name", "account_name"],
		order_by="lft",
	)
	return [a for a in accounts if a.name not in partner_accounts]


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def profit_source_account_query(doctype, txt, searchfield, start, page_len, filters):
	company = filters.get("company")
	if not company:
		return []
	txt = (txt or "").lower()
	results = [
		(a["name"], a["account_name"])
		for a in get_profit_source_accounts(company)
		if txt in a["name"].lower() or txt in a["account_name"].lower()
	]
	return results[start : start + page_len]


def _can_read_balance(account):
	"""A partner's own accounts: whoever may read that Partner. Any other account (bank, reserves): only users who may read
	the ledger (GL Entry) and that account."""
	for field in ("capital_account", "current_account"):
		partner = frappe.db.get_value("Partner", {field: account}, "name")
		if partner:
			return frappe.has_permission("Partner", "read", doc=partner)
	return frappe.has_permission("GL Entry", "read") and frappe.has_permission("Account", "read", doc=account)


@frappe.whitelist()
def get_account_balance(company, account=None, posting_date=None):
	if not company:
		frappe.throw("Company is required.")
	if not account:
		return {"account": None, "balance": 0}
	if frappe.db.get_value("Account", account, "company") != company:
		frappe.throw(f"Account {account} does not belong to company {company}.")
	if not _can_read_balance(account):
		frappe.throw(f"Not permitted to read the balance of {account}.", frappe.PermissionError)
	# signed: a minus means overdrawn (0.3.0 sign fix)
	return {"account": account, "balance": get_normal_balance(account, company, posting_date)}
