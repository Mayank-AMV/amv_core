import frappe

from amv_core.accounting.posting import cancel_entries
from amv_core.amv_capital.services.journal import (
	cancel_linked_journal_entry,
	create_linked_journal_entry,
	default_remark,
)


def get_account_entries(doc):
	partner = frappe.get_doc("Partner", doc.partner)
	return [
		{"account": doc.received_in, "debit": doc.amount},
		{"account": partner.capital_account, "credit": doc.amount},
	]


def create_capital_contribution(doc):
	# 0.4.0: through a linked Journal Entry (bank reconciliation sees it)
	create_linked_journal_entry(doc, get_account_entries(doc), doc.received_in, default_remark(doc, "capital from"))


def cancel_capital_contribution(doc):
	if doc.journal_entry:
		cancel_linked_journal_entry(doc.journal_entry)
	else:
		# an entry submitted before 0.4.0 that the catch-up patch did not convert: its own ledger lines are reversed
		cancel_entries(doc, get_account_entries(doc))
