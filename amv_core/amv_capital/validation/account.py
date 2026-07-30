import frappe


def validate_partner_account(partner, partner_account):
    """Ensure the selected account belongs to the selected partner."""

    partner = frappe.get_doc("Partner", partner)

    valid_accounts = {
        partner.capital_account,
        partner.current_account,
    }

    if partner_account not in valid_accounts:
        frappe.throw(
            "Selected Partner Account does not belong to the selected Partner."
        )
