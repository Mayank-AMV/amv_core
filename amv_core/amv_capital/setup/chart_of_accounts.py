from amv_core.amv_capital.accounts.groups import (
    ensure_partner_account_groups,
)


def setup_company_chart(company):
    """Initialize the AMV Capital chart of accounts for a company."""

    return ensure_partner_account_groups(company)
