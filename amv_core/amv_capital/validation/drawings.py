from amv_core.amv_capital.validation.account import validate_partner_account
from amv_core.amv_capital.validation.common import (
	validate_bank_or_cash_account,
	validate_bank_reference,
	validate_partner,
	validate_positive_amount,
)


def validate_drawing(doc):
	validate_positive_amount(doc.amount)
	validate_partner(doc.partner, doc.company)
	validate_partner_account(partner=doc.partner, partner_account=doc.partner_account)
	validate_bank_or_cash_account(doc.paid_from, doc.company, "Paid From")
	validate_bank_reference(doc, doc.paid_from)
