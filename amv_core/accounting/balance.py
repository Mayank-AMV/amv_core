from erpnext.accounts.utils import get_balance_on


def get_accounting_balance(account, company, as_on_date=None):
    """
    Returns the raw ERPNext accounting balance.

    Debit balances  -> Positive
    Credit balances -> Negative
    """

    return get_balance_on(
        account=account,
        company=company,
        date=as_on_date,
    )


def get_business_balance(account, company, as_on_date=None):
    """
    Returns the business balance.

    Business modules display balances as positive values regardless
    of whether the underlying ledger balance is debit or credit.
    """

    return abs(
        get_accounting_balance(
            account=account,
            company=company,
            as_on_date=as_on_date,
        )
    )
