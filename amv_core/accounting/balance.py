import frappe
from erpnext.accounts.utils import get_balance_on
from frappe.utils import flt

# Root types whose NORMAL balance is a credit (the money is owed TO someone: partners' capital, reserves, loans, income).
CREDIT_NORMAL_ROOT_TYPES = ("Liability", "Equity", "Income")


def get_accounting_balance(account, company, as_on_date=None):
	"""Raw ERPNext ledger balance: debit balance = plus, credit balance = minus."""
	return flt(get_balance_on(account=account, company=company, date=as_on_date))


def to_normal_sign(raw_balance, root_type):
	"""Turn a raw ledger balance (debit = plus) into the account's NORMAL sign.

	Credit-normal accounts (partners' capital / current accounts, reserves) are plus when the firm owes the money and
	MINUS when they are overdrawn. Debit-normal accounts (bank, cash) are plus when money is there and MINUS in overdraft.
	The sign is never thrown away (release 0.3.0: the old abs() let an overdrawn partner draw more).
	"""
	raw_balance = flt(raw_balance)
	return -raw_balance if root_type in CREDIT_NORMAL_ROOT_TYPES else raw_balance


def get_normal_balance(account, company, as_on_date=None):
	"""Balance of an account in its normal sign (see to_normal_sign)."""
	if not account:
		return 0
	root_type = frappe.db.get_value("Account", account, "root_type")
	return to_normal_sign(get_accounting_balance(account, company, as_on_date), root_type)
