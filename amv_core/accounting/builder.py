import frappe


def build_gl_dict(doc, entry):
    """
    Build a General Ledger dictionary for ERPNext.

    Parameters
    ----------
    doc
        Business document (Capital Contribution, Drawings, etc.)

    entry
        Dictionary containing account/debit/credit values.
    """

    gl_dict = frappe._dict(
        {
            "company": str(doc.company),
            "posting_date": doc.posting_date,
            "voucher_type": str(doc.doctype),
            "voucher_no": str(doc.name),
            "remarks": doc.get("remarks"),
            "debit": 0,
            "credit": 0,
            "debit_in_account_currency": 0,
            "credit_in_account_currency": 0,
            "is_opening": "No",
        }
    )

    gl_dict.update(entry)

    return gl_dict
