import frappe


def create_journal_entry(
    company,
    posting_date,
    remark,
    accounts,
    voucher_type="Journal Entry",
):
    """
    Create and submit a Journal Entry.

    accounts = [
        {
            "account": "...",
            "debit": 100,
            "credit": 0,
        },
        {
            "account": "...",
            "debit": 0,
            "credit": 100,
        },
    ]
    """

    journal_entry = frappe.new_doc("Journal Entry")

    journal_entry.voucher_type = voucher_type
    journal_entry.company = company
    journal_entry.posting_date = posting_date
    journal_entry.user_remark = remark

    for row in accounts:
        journal_entry.append(
            "accounts",
            {
                "account": row["account"],
                "debit_in_account_currency": row.get("debit", 0),
                "credit_in_account_currency": row.get("credit", 0),
            },
        )

    journal_entry.insert(ignore_permissions=True)
    journal_entry.submit()

    return journal_entry.name


def cancel_journal_entry(journal_entry_name):
    """Cancel an existing Journal Entry."""

    if not journal_entry_name:
        return

    journal_entry = frappe.get_doc(
        "Journal Entry",
        journal_entry_name,
    )

    if journal_entry.docstatus == 1:
        journal_entry.cancel()
