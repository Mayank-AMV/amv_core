from amv_core.accounting.posting import cancel_entries
from amv_core.amv_capital.services.journal import (
	cancel_linked_journal_entry,
	create_linked_journal_entry,
	default_remark,
)


def get_account_entries(doc):
	return [
		{"account": doc.partner_account, "debit": doc.amount},
		{"account": doc.paid_from, "credit": doc.amount},
	]


def create_drawing(doc):
	# the checks run in Drawings.validate() (before save and again before submit); 0.4.0: through a linked Journal Entry
	create_linked_journal_entry(doc, get_account_entries(doc), doc.paid_from, default_remark(doc, "drawing by"))


def cancel_drawing(doc):
	if doc.journal_entry:
		cancel_linked_journal_entry(doc.journal_entry)
	else:
		cancel_entries(doc, get_account_entries(doc))
