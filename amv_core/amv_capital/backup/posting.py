import frappe

from erpnext.accounts.general_ledger import make_gl_entries


def _build_gl_map(doc, entries):
    """Build ERPNext GL map."""

    return [doc.get_gl_dict(entry) for entry in entries]


def post_entries(doc, entries):
    """Post General Ledger entries."""

    gl_map = _build_gl_map(doc, entries)

    if not gl_map:
        frappe.throw("No General Ledger entries to post.")

    make_gl_entries(gl_map)


def cancel_entries(doc, entries):
    """Reverse General Ledger entries."""

    gl_map = _build_gl_map(doc, entries)

    if not gl_map:
        frappe.throw("No General Ledger entries to cancel.")

    make_gl_entries(gl_map, cancel=True)
