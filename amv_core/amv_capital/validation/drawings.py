from amv_core.amv_capital.validation.common import validate_positive_amount
from amv_core.amv_capital.validation.account import validate_partner_account


def validate_drawing(doc):
    validate_positive_amount(doc.amount)
    validate_partner_account(
        partner=doc.partner,
        partner_account=doc.partner_account,
    )
