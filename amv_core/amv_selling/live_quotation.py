"""The finished quotation while it is still being made (public/js/selling/quotation_page.js), in any of its three copies (papers.py): what is on
the screen, worked out and printed by the same steps as on saving, without saving anything."""

import frappe
from frappe.utils import cint, strip_html
from frappe.www.printview import get_html_and_style

from amv_core.amv_selling.papers import PAPERS
from amv_core.amv_selling.quotation_print import QUOTATION

POINT = "amv_live_quotation"


@frappe.whitelist(methods=["POST"])
def sheet(doc, paper="customer"):
	"""{html, style} of the printed page, or {why} when it could not be saved like this either."""
	if paper not in PAPERS:
		frappe.throw("This paper is not known")
	given = frappe.parse_json(doc)
	if not isinstance(given, dict) or given.get("doctype") != QUOTATION or cint(given.get("docstatus")):
		frappe.throw("Only for a quotation in draft", frappe.PermissionError)
	quotation = frappe.get_doc(given)
	new = quotation.is_new()
	quotation.check_permission("create" if new else "write")
	frappe.db.savepoint(POINT)
	try:
		for step in ("before_validate", "validate"):  # ERPNext's sums, GST per row, and our own checks
			quotation.run_method(step)
		out = get_html_and_style(doc={**quotation.as_dict(), "__islocal": cint(new)}, print_format=PAPERS[paper][0], no_letterhead=0)
		return {"html": out["html"], "style": out["style"]}
	except frappe.ValidationError as e:
		return {"why": strip_html(str(e))}
	finally:
		frappe.db.rollback(save_point=POINT)
		frappe.clear_messages()  # what the checks had to say belongs to saving, not to every change
