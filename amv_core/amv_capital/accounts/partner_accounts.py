import frappe
from frappe.model.rename_doc import rename_doc

from amv_core.amv_capital.accounts.groups import (
    ensure_partner_account_groups,
)
from amv_core.amv_capital.accounts.manager import (
    create_account_if_missing,
)

ACCOUNT_KINDS = (("capital_account", "Capital A/c"), ("current_account", "Current A/c"))


def partner_account_name(partner_name, kind):
    """The account name (without the company abbreviation) of a partner's capital / current account. Pure function."""
    return f"{partner_name} - {kind}"


def account_doc_name(account_name, abbr, account_number=None):
    """ERPNext's Account name: "<number> - <name> - <abbr>" or "<name> - <abbr>" (erpnext get_account_autoname, v16.62).
    Pure function."""
    parts = [account_name.strip(), abbr]
    if (account_number or "").strip():
        parts.insert(0, account_number.strip())
    return " - ".join(parts)


def ensure_partner_accounts(partner):
    """Create the GL accounts for a Partner."""

    groups = ensure_partner_account_groups(partner.company)

    capital_account = create_account_if_missing(
        company=partner.company,
        account_name=partner_account_name(partner.partner_name, "Capital A/c"),
        parent_account=groups["partners_capital_accounts"],
        is_group=False,
    )

    current_account = create_account_if_missing(
        company=partner.company,
        account_name=partner_account_name(partner.partner_name, "Current A/c"),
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


def sync_partner_account_names(partner):
    """0.4.0: when a partner is renamed (the form's title / Rename - the only way Frappe 16 lets the name change), their Capital / Current accounts follow, so the Chart
    of Accounts and every report show the new name. The accounts keep their ledger lines; only the name changes (Frappe's
    rename also updates every entry that points to the account). Does nothing when the names already match."""
    abbr = frappe.get_cached_value("Company", partner.company, "abbr")
    changed = {}
    for field, kind in ACCOUNT_KINDS:
        old = partner.get(field)
        if not old or not frappe.db.exists("Account", old):
            continue
        want_name = partner_account_name(partner.partner_name, kind)
        number = frappe.db.get_value("Account", old, "account_number")
        new = account_doc_name(want_name, abbr, number)
        if old == new:
            continue
        if frappe.db.exists("Account", new):
            frappe.throw(f"An account named {new} already exists - choose another partner name.")
        frappe.db.set_value("Account", old, "account_name", want_name, update_modified=False)
        # the partner record was already checked for write permission; the account follows it
        rename_doc("Account", old, new, force=True, ignore_permissions=True, show_alert=False, rebuild_search=False)
        changed[field] = new
    if changed:
        frappe.db.set_value("Partner", partner.name, changed, update_modified=False)
        for field, new in changed.items():
            partner.set(field, new)
    return changed
