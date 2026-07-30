import frappe
from amv_core.accounting.balance import get_business_balance

@frappe.whitelist()
def get_all_partner_accounts(company=None):
    accounts = []

    filters = {}

    if company:
        filters["company"] = company

    partners = frappe.get_all(
        "Partner",
        filters=filters,
        fields=["capital_account", "current_account"],
    )

    for partner in partners:
        if partner.capital_account:
            accounts.append(partner.capital_account)

        if partner.current_account:
            accounts.append(partner.current_account)

    return accounts

@frappe.whitelist()
def get_partner_accounts(partner):
    partner = frappe.get_doc("Partner", partner)

    return {
        "capital_account": partner.capital_account,
        "current_account": partner.current_account,
    }


@frappe.whitelist()
def get_partner_by_account(account):
    partner = frappe.db.get_value(
        "Partner",
        {
            "capital_account": account,
        },
        "name",
    )

    if not partner:
        partner = frappe.db.get_value(
            "Partner",
            {
                "current_account": account,
            },
            "name",
        )

    return partner

@frappe.whitelist()
def get_payment_accounts():
    return frappe.get_all(
        "Account",
        filters={
            "account_type": ["in", ["Bank", "Cash"]],
            "is_group": 0,
            "disabled": 0,
        },
        pluck="name",
    )

@frappe.whitelist()
def get_partner_balance(account):
    pass


@frappe.whitelist()
def get_profit_source_accounts(company):
    if not company:
        frappe.throw("Company is required.")

    partner_accounts = set(get_all_partner_accounts(company))

    capital_group = frappe.get_value(
        "Account",
        {
            "company": company,
            "account_name": "Capital Account",
            "is_group": 1,
        },
        ["lft", "rgt"],
        as_dict=True,
    )

    if not capital_group:
        frappe.throw(f"Capital Account not found for company {company}")

    accounts = frappe.get_all(
        "Account",
        filters={
            "company": company,
            "disabled": 0,
            "is_group": 0,
            "lft": [">", capital_group.lft],
            "rgt": ["<", capital_group.rgt],
        },
        fields=[
            "name",
            "account_name",
        ],
        order_by="lft",
    )

    return [
        account
        for account in accounts
        if account.name not in partner_accounts
    ]



@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def profit_source_account_query(
    doctype,
    txt,
    searchfield,
    start,
    page_len,
    filters,
):
    company = filters.get("company")

    if not company:
        return []

    accounts = get_profit_source_accounts(company)

    results = []

    txt = (txt or "").lower()

    for account in accounts:
        if (
            txt in account["name"].lower()
            or txt in account["account_name"].lower()
        ):
            results.append(
                (
                    account["name"],
                    account["account_name"],
                )
            )

    return results[start : start + page_len]

@frappe.whitelist()
def get_account_balance(company, account=None, posting_date=None):
    if not company:
        frappe.throw("Company is required.")

    if not account:
        return {
            "account": None,
            "balance": 0,
        }

    return {
        "account": account,
        "balance": get_business_balance(
            account=account,
            company=company,
            as_on_date=posting_date,
        ),
    }
