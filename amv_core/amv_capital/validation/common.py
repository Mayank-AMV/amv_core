import frappe
from frappe.utils import flt


def validate_positive_amount(amount):
	if flt(amount) <= 0:
		frappe.throw("Amount must be greater than zero.")


def validate_partner(partner, company):
	"""The partner must exist, belong to the document's company, be Active and have both ledger accounts."""
	p = frappe.db.get_value(
		"Partner", partner, ["name", "company", "status", "capital_account", "current_account"], as_dict=True
	)
	if not p:
		frappe.throw(f"Partner {partner} not found.")
	if p.company != company:
		frappe.throw(f"Partner {partner} belongs to company {p.company}, not {company}.")
	if p.status != "Active":
		frappe.throw(f"Partner {partner} is {p.status} - only an Active partner can be used.")
	if not p.capital_account or not p.current_account:
		frappe.throw(f"Partner {partner} has no Capital / Current account yet.")
	return p


def validate_bank_or_cash_account(account, company, label):
	"""The account must be a Bank or Cash ledger (not a group, not disabled) of the same company."""
	a = frappe.db.get_value(
		"Account", account, ["company", "account_type", "is_group", "disabled"], as_dict=True
	)
	if not a:
		frappe.throw(f"{label}: account {account} not found.")
	if a.company != company:
		frappe.throw(f"{label}: account {account} belongs to company {a.company}, not {company}.")
	if a.is_group or a.disabled:
		frappe.throw(f"{label}: account {account} is a group or disabled.")
	if a.account_type not in ("Bank", "Cash"):
		frappe.throw(f"{label}: account {account} is not a Bank or Cash account.")
	return a


def validate_bank_reference(doc, account):
	"""0.4.0: money through a BANK account needs the bank's Reference No. (UTR / transaction id) and Reference Date - the linked
	Journal Entry is a Bank Entry (ERPNext requires both) and Bank Reconciliation matches on them. Checked at Submit only, so a
	draft can be saved before the bank statement is at hand."""
	if doc.docstatus != 1 or frappe.db.get_value("Account", account, "account_type") != "Bank":
		return
	if not (doc.get("reference_no") or "").strip() or not doc.get("reference_date"):
		frappe.throw("Reference No. (the bank's UTR / transaction id) and Reference Date are required to submit a bank entry.")
