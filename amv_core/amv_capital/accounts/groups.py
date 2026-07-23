import frappe

from amv_core.amv_capital.accounts.manager import (
    create_account_if_missing,
)


def ensure_partner_account_groups(company):
    """Initialize partner account groups for a company."""

    capital_account = frappe.db.get_value(
        "Account",
        {
            "company": company,
            "account_name": "Capital Account",
            "is_group": 1,
        },
        "name",
    )

    if not capital_account:
        frappe.throw(
            f"Capital Account group not found for company '{company}'."
        )

    partners_capital = create_account_if_missing(
        company=company,
        account_name="Partners' Capital",
        parent_account=capital_account,
        is_group=True,
    )

    partners_capital_accounts = create_account_if_missing(
        company=company,
        account_name="Partners' Capital Accounts",
        parent_account=partners_capital,
        is_group=True,
    )

    partners_current_accounts = create_account_if_missing(
        company=company,
        account_name="Partners' Current Accounts",
        parent_account=partners_capital,
        is_group=True,
    )

    return {
        "capital_root": capital_account,
        "partners_capital": partners_capital,
        "partners_capital_accounts": partners_capital_accounts,
        "partners_current_accounts": partners_current_accounts,
    }
