import frappe

from amv_core.amv_capital.accounts.manager import (
    create_account_if_missing,
)

from amv_core.amv_capital.accounts.groups import (
    ensure_partner_account_groups,
)


def ensure_partner_accounts(partner):
    """Create the GL accounts for a Partner."""

    groups = ensure_partner_account_groups(partner.company)

    capital_account = create_account_if_missing(
        company=partner.company,
        account_name=f"{partner.partner_name} - Capital A/c",
        parent_account=groups["partners_capital_accounts"],
        is_group=False,
    )

    current_account = create_account_if_missing(
        company=partner.company,
        account_name=f"{partner.partner_name} - Current A/c",
        parent_account=groups["partners_current_accounts"],
        is_group=False,
    )

    frappe.db.set_value(
        "Partner",
        partner.name,
        {
            "capital_account": capital_account,
            "current_account": current_account,
        },
    )
