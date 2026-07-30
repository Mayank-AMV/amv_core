import frappe

from amv_core.accounting.balance import get_business_balance
from amv_core.accounting.posting import (
    post_entries,
    cancel_entries,
)


def calculate_profit_appropriation(doc):
    _validate_inputs(doc)
    _load_partners(doc)
    _calculate_interest(doc)
    _validate_interest_limit(doc)
    _calculate_profit_share(doc)
    _calculate_partner_appropriation(doc)
    _update_summary(doc)


def get_account_entries(doc):
    entries = [
        {
            "account": doc.source_account,
            "debit": doc.total_profit_appropriated,
        }
    ]

    for row in doc.partner_appropriation:
        entries.append(
            {
                "account": row.current_account,
                "credit": row.total_allocation,
            }
        )

    return entries


def create_profit_appropriation(doc):
    entries = get_account_entries(doc)

    post_entries(doc, entries)


def cancel_profit_appropriation(doc):
    entries = get_account_entries(doc)

    cancel_entries(doc, entries)


def _validate_inputs(doc):
    if not doc.company:
        frappe.throw("Company is required.")

    if not doc.source_account:
        frappe.throw("Source Account is required.")

    if doc.amount_to_appropriate is None:
        frappe.throw("Amount to Appropriate is required.")

    if doc.amount_to_appropriate < 0:
        frappe.throw("Amount to Appropriate cannot be negative.")

    if doc.amount_to_appropriate > doc.available_balance:
        frappe.throw(
            "Amount to Appropriate cannot exceed the Available Balance."
        )

    if doc.interest_on_capital_rate_percentage is None:
        frappe.throw("Interest on Capital Rate is required.")

    if doc.interest_on_capital_rate_percentage < 0:
        frappe.throw("Interest on Capital Rate cannot be negative.")


def _load_partners(doc):
    partners = frappe.get_all(
        "Partner",
        filters={
            "company": doc.company,
            "status": "Active",
        },
        fields=[
            "name",
            "partner_name",
            "capital_account",
            "current_account",
            "profit_share_percentage",
        ],
        order_by="partner_name",
    )

    if not partners:
        frappe.throw("No active partners found for the selected company.")

    doc.set("interest_allocation", [])
    doc.set("profit_sharing", [])
    doc.set("partner_appropriation", [])

    for partner in partners:
        if not partner.capital_account:
            frappe.throw(
                f"Capital Account is not configured for Partner '{partner.partner_name}'."
            )

        if not partner.current_account:
            frappe.throw(
                f"Current Account is not configured for Partner '{partner.partner_name}'."
            )

        capital_balance = get_business_balance(
            account=partner.capital_account,
            company=doc.company,
        )

        doc.append(
            "interest_allocation",
            {
                "partner": partner.name,
                "capital_account": partner.capital_account,
                "capital_balance": capital_balance,
                "interest_rate": doc.interest_on_capital_rate_percentage,
                "interest_on_capital": 0,
            },
        )

        doc.append(
            "profit_sharing",
            {
                "partner": partner.name,
                "profit_share_percentage": partner.profit_share_percentage,
                "profit_share": 0,
            },
        )

        doc.append(
            "partner_appropriation",
            {
                "partner": partner.name,
                "current_account": partner.current_account,
                "interest_on_capital": 0,
                "profit_share": 0,
                "total_allocation": 0,
            },
        )


def _calculate_interest(doc):
    total_interest = 0

    for row in doc.interest_allocation:
        row.interest_on_capital = (
            row.capital_balance
            * row.interest_rate
            / 100
        )

        total_interest += row.interest_on_capital

    doc.total_interest_on_capital = total_interest


def _validate_interest_limit(doc):
    if doc.total_interest_on_capital > doc.amount_to_appropriate:
        frappe.throw(
            (
                "Total Interest on Capital ({0}) exceeds the Amount to Appropriate ({1}).<br><br>"
                "Either:<br>"
                "• Reduce the Interest on Capital Rate, or<br>"
                "• Set the Interest on Capital Rate to 0% if you only want to distribute profit."
            ).format(
                frappe.format_value(
                    doc.total_interest_on_capital,
                    {"fieldtype": "Currency"},
                ),
                frappe.format_value(
                    doc.amount_to_appropriate,
                    {"fieldtype": "Currency"},
                ),
            ),
            title="Interest exceeds Amount to Appropriate",
        )


def _calculate_profit_share(doc):
    remaining_profit = (
        doc.amount_to_appropriate
        - doc.total_interest_on_capital
    )

    doc.remaining_profit = remaining_profit

    total_allocated = 0

    for i, row in enumerate(doc.profit_sharing):
        if i == len(doc.profit_sharing) - 1:
            profit_share = remaining_profit - total_allocated
        else:
            profit_share = round(
                remaining_profit
                * row.profit_share_percentage
                / 100,
                2,
            )
            total_allocated += profit_share

        row.profit_share = profit_share


def _calculate_partner_appropriation(doc):
    interest_map = {
        row.partner: row.interest_on_capital
        for row in doc.interest_allocation
    }

    profit_map = {
        row.partner: row.profit_share
        for row in doc.profit_sharing
    }

    for row in doc.partner_appropriation:
        row.interest_on_capital = interest_map.get(
            row.partner,
            0,
        )

        row.profit_share = profit_map.get(
            row.partner,
            0,
        )

        row.total_allocation = (
            row.interest_on_capital
            + row.profit_share
        )


def _update_summary(doc):
    doc.total_profit_shared = sum(
        row.profit_share
        for row in doc.profit_sharing
    )

    doc.total_interest_allocated = sum(
        row.interest_on_capital
        for row in doc.interest_allocation
    )

    doc.total_profit_appropriated = (
        doc.total_interest_allocated
        + doc.total_profit_shared
    )
