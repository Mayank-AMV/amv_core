from amv_core.amv_capital.validation.common import (
	validate_bank_or_cash_account,
	validate_bank_reference,
	validate_partner,
	validate_positive_amount,
)


def validate_capital_contribution(doc):
	"""Server checks (also protect drafts made through the API, which skip the browser's filters)."""
	validate_positive_amount(doc.amount)
	validate_partner(doc.partner, doc.company)
	validate_bank_or_cash_account(doc.received_in, doc.company, "Received In")
	validate_bank_reference(doc, doc.received_in)
