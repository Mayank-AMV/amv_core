import frappe
from frappe import _
from frappe.utils import add_days

from amv_core.accounting.balance import get_normal_balance


def execute(filters=None):
    columns = get_columns()
    data = get_data(filters)

    return columns, data


def get_columns():
    return [
        {
            "label": _("Date"),
            "fieldname": "posting_date",
            "fieldtype": "Date",
            "width": 110,
        },
        {
            "label": _("Entry Type"),
            "fieldname": "entry_type",
            "fieldtype": "Data",
            "width": 170,
        },
        {
            "label": _("Voucher"),
            "fieldname": "voucher_no",
            "fieldtype": "Dynamic Link",
            "options": "voucher_type",
            "width": 180,
        },
        {
            "label": _("Account"),
            "fieldname": "account",
            "fieldtype": "Data",
            "width": 100,
        },
        {
            "label": _("Debit"),
            "fieldname": "debit",
            "fieldtype": "Currency",
            "width": 120,
        },
        {
            "label": _("Credit"),
            "fieldname": "credit",
            "fieldtype": "Currency",
            "width": 120,
        },
        {
            "label": _("Capital A/C"),
            "fieldname": "capital_balance",
            "fieldtype": "Currency",
            "width": 140,
        },
        {
            "label": _("Current A/C"),
            "fieldname": "current_balance",
            "fieldtype": "Currency",
            "width": 140,
        },
        {
            "label": _("Total"),
            "fieldname": "total_balance",
            "fieldtype": "Currency",
            "width": 140,
        },
    ]


def get_data(filters):
    if not filters:
        return []

    partner = frappe.get_doc("Partner", filters.partner)
    partner.check_permission("read")

    # 0.3.0: the opening balance keeps its sign (credit = plus), like the running balance below

    opening_date = add_days(filters.from_date, -1)

    opening_capital = get_normal_balance(
        partner.capital_account,
        filters.company,
        opening_date,
    )

    opening_current = get_normal_balance(
        partner.current_account,
        filters.company,
        opening_date,
    )

    capital_balance = opening_capital
    current_balance = opening_current

    data = [
        {
            "posting_date": opening_date,
            "entry_type": "Opening Balance",
            "voucher_type": "",
            "voucher_no": "",
            "account": "",
            "debit": 0,
            "credit": 0,
            "capital_balance": capital_balance,
            "current_balance": current_balance,
            "total_balance": capital_balance + current_balance,
        }
    ]

    gl_entries = frappe.get_all(
        "GL Entry",
        filters={
            "company": filters.company,
            "account": [
                "in",
                [
                    partner.capital_account,
                    partner.current_account,
                ],
            ],
            "posting_date": [
                "between",
                [filters.from_date, filters.to_date],
            ],
            "docstatus": 1,
            "is_cancelled": 0,
        },
        fields=[
            "posting_date",
            "voucher_type",
            "voucher_no",
            "account",
            "debit",
            "credit",
            "creation",
        ],
        order_by="posting_date asc, creation asc",
    )

    # 0.4.0: Capital Contribution / Drawings post through a linked Journal Entry - show the partner document, not the Journal Entry
    source = {}
    je_names = [gl.voucher_no for gl in gl_entries if gl.voucher_type == "Journal Entry"]
    if je_names:
        for dt in ("Capital Contribution", "Drawings"):
            for row in frappe.get_all(dt, filters={"journal_entry": ["in", je_names]}, fields=["name", "journal_entry"]):
                source[row.journal_entry] = (dt, row.name)

    for gl in gl_entries:
        if gl.voucher_type == "Journal Entry" and gl.voucher_no in source:
            gl.voucher_type, gl.voucher_no = source[gl.voucher_no]

        if gl.account == partner.capital_account:
            account_name = "Capital"
            capital_balance += gl.credit - gl.debit
        else:
            account_name = "Current"
            current_balance += gl.credit - gl.debit

        data.append(
            {
                "posting_date": gl.posting_date,
                "entry_type": gl.voucher_type,
                "voucher_type": gl.voucher_type,
                "voucher_no": gl.voucher_no,
                "account": account_name,
                "debit": gl.debit,
                "credit": gl.credit,
                "capital_balance": capital_balance,
                "current_balance": current_balance,
                "total_balance": capital_balance + current_balance,
            }
        )

    data.append(
        {
            "posting_date": filters.to_date,
            "entry_type": "Closing Balance",
            "voucher_type": "",
            "voucher_no": "",
            "account": "",
            "debit": 0,
            "credit": 0,
            "capital_balance": capital_balance,
            "current_balance": current_balance,
            "total_balance": capital_balance + current_balance,
        }
    )

    return data
