# Copyright (c) 2026, AMV Sandbox and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from amv_core.accounting.balance import get_normal_balance


def execute(filters: dict | None = None):
    columns = get_columns()
    data = get_data(filters or {})

    return columns, data


def execute_snapshot_report(filters: dict | None = None):
    columns = get_columns()
    data = get_data(filters or {})

    return columns, data


def get_columns() -> list[dict]:
    return [
        {
            "label": _("Partner"),
            "fieldname": "partner",
            "fieldtype": "Link",
            "options": "Partner",
            "width": 220,
        },
        {
            "label": _("Capital Balance"),
            "fieldname": "capital_balance",
            "fieldtype": "Currency",
            "width": 180,
        },
        {
            "label": _("Current Balance"),
            "fieldname": "current_balance",
            "fieldtype": "Currency",
            "width": 180,
        },
        {
            "label": _("Total Balance"),
            "fieldname": "total_balance",
            "fieldtype": "Currency",
            "width": 180,
        },
    ]


def get_data(filters: dict) -> list[dict]:
    company = filters.get("company")
    as_on_date = filters.get("as_on_date")

    data = []

    for partner in get_partners(filters):
        capital_balance = get_normal_balance(
            account=partner.capital_account,
            company=company,
            as_on_date=as_on_date,
        )

        current_balance = get_normal_balance(
            account=partner.current_account,
            company=company,
            as_on_date=as_on_date,
        )

        data.append(
            {
                "partner": partner.name,
                "capital_balance": capital_balance,
                "current_balance": current_balance,
                "total_balance": capital_balance + current_balance,
            }
        )

    return data


def get_partners(filters: dict):
    # 0.3.0: only the chosen company's partners (before: every company); get_list applies the user's rights
    partner_filters = {"company": filters.get("company")}

    if filters.get("partner"):
        partner_filters["name"] = filters["partner"]

    return frappe.get_list(
        "Partner",
        filters=partner_filters,
        fields=[
            "name",
            "capital_account",
            "current_account",
        ],
        order_by="partner_name",
    )
