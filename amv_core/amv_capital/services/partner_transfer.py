"""0.4.0: move money between a partner's Capital account and Current account (e.g. to fix the capital as the deed says, or to
carry interest / remuneration into capital). The Partner form's button makes a DRAFT Journal Entry; a person checks and submits
it (normal Journal Entry rights apply - nothing is submitted here)."""

import frappe
from frappe.utils import flt, getdate, nowdate

CURRENT_TO_CAPITAL = "Current to Capital"
CAPITAL_TO_CURRENT = "Capital to Current"


def transfer_rows(direction, capital_account, current_account, amount):
	"""Journal rows for a transfer. Partner accounts hold credit balances, so the account that GROWS is credited.
	Pure function (tests/test_partner.py)."""
	amount = flt(amount)
	if amount <= 0:
		frappe.throw("The amount must be more than zero.")
	if direction == CURRENT_TO_CAPITAL:
		take, give = current_account, capital_account
	elif direction == CAPITAL_TO_CURRENT:
		take, give = capital_account, current_account
	else:
		frappe.throw(f"Direction must be '{CURRENT_TO_CAPITAL}' or '{CAPITAL_TO_CURRENT}'.")
	return [{"account": take, "debit": amount, "credit": 0}, {"account": give, "debit": 0, "credit": amount}]


@frappe.whitelist(methods=["POST"])
def make_capital_transfer(partner: str, direction: str, amount: float, posting_date: str | None = None, remark: str | None = None):
	p = frappe.get_doc("Partner", partner)
	p.check_permission("read")
	if not p.capital_account or not p.current_account:
		frappe.throw(f"Partner {p.name} has no capital / current account yet.")
	rows = transfer_rows(direction, p.capital_account, p.current_account, amount)
	text = f"Partner {p.name}: {direction.lower()}" + (f" - {remark}" if remark else "")
	je = frappe.new_doc("Journal Entry")
	je.voucher_type = "Journal Entry"
	je.company = p.company
	je.posting_date = getdate(posting_date or nowdate())
	je.user_remark = text
	je.title = f"Partner transfer {p.name}"
	for row in rows:
		je.append(
			"accounts",
			{
				"account": row["account"],
				"debit_in_account_currency": row["debit"],
				"credit_in_account_currency": row["credit"],
				"user_remark": text,
			},
		)
	je.insert()  # normal rights: the person must be allowed to create Journal Entries; stays a draft
	return je.name
