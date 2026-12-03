import frappe
from erpnext.accounts.general_ledger import make_gl_entries
from frappe.utils import flt

from amv_core.accounting.builder import build_gl_dict


def _build_gl_map(doc, entries):
	# lines with no amount are left out (a partner with a zero share must not create an empty ledger line)
	entries = [e for e in entries if flt(e.get("debit")) or flt(e.get("credit"))]
	return [build_gl_dict(doc, entry) for entry in entries]


def post_entries(doc, entries):
	gl_map = _build_gl_map(doc, entries)
	if not gl_map:
		frappe.throw(f"{doc.doctype} {doc.name}: nothing to post - all amounts are zero.")
	make_gl_entries(gl_map)


def cancel_entries(doc, entries):
	gl_map = _build_gl_map(doc, entries)
	if gl_map:
		make_gl_entries(gl_map, cancel=True)
