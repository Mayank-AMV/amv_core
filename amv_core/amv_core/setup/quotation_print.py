"""Our quotation layout (print_format/lantav_quotation) is the one ERPNext offers first on Quotation.

Set once, the way ERPNext's own button "Set as Default" does it. A site that already chose another format keeps its choice."""

import frappe

FORMAT = "Lantav Quotation"
QUOTATION = "Quotation"
CHOICE = {"doc_type": QUOTATION, "doctype_or_field": "DocType", "property": "default_print_format"}


def ensure_default_format():
	if not (frappe.db.exists("DocType", QUOTATION) and frappe.db.exists("Print Format", FORMAT)):
		return
	if frappe.db.exists("Property Setter", CHOICE):
		return
	frappe.make_property_setter(
		{"doctype": QUOTATION, "doctype_or_field": "DocType", "property": "default_print_format", "value": FORMAT})
	frappe.clear_cache(doctype=QUOTATION)
