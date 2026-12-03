from amv_core.accounting.posting import cancel_entries, post_entries


def get_account_entries(doc):
	return [
		{"account": doc.partner_account, "debit": doc.amount},
		{"account": doc.paid_from, "credit": doc.amount},
	]


def create_drawing(doc):
	# the checks run in Drawings.validate() (before save and again before submit)
	post_entries(doc, get_account_entries(doc))


def cancel_drawing(doc):
	cancel_entries(doc, get_account_entries(doc))
