from amv_core.accounting.posting import post_entries, cancel_entries

from amv_core.amv_capital.validation.drawings import validate_drawing


def get_account_entries(doc):
    return [
        {
            "account": doc.partner_account,
            "debit": doc.amount,
        },
        {
            "account": doc.paid_from,
            "credit": doc.amount,
        },
    ]


def create_drawing(doc):
    validate_drawing(doc)
    entries = get_account_entries(doc)
    post_entries(doc, entries)


def cancel_drawing(doc):
    entries = get_account_entries(doc)
    cancel_entries(doc, entries)
