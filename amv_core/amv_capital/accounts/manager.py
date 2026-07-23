import frappe


def create_account_if_missing(
    company,
    account_name,
    parent_account,
    is_group,
):
    """Create an account if it does not already exist."""

    existing = frappe.db.get_value(
        "Account",
        {
            "company": company,
            "account_name": account_name,
        },
        "name",
    )

    if existing:
        return existing

    account = frappe.get_doc(
        {
            "doctype": "Account",
            "account_name": account_name,
            "company": company,
            "parent_account": parent_account,
            "is_group": 1 if is_group else 0,
        }
    )

    account.insert(ignore_permissions=True)

    return account.name
