import frappe

from amv_core.accounting.posting import post_entries, cancel_entries


def get_account_entries(doc):
    partner = frappe.get_doc("Partner", doc.partner)

    return [
        {
            "account": doc.received_in,
            "debit": doc.amount,
        },
        {
            "account": partner.capital_account,
            "credit": doc.amount,
        },
    ]


def create_capital_contribution(doc):
    post_entries(doc, get_account_entries(doc))


def cancel_capital_contribution(doc):
    cancel_entries(doc, get_account_entries(doc))
