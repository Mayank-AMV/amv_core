"""Our quotation layout (print_format/lantav_quotation): offered first on Quotation, shown on its tab Preview, and the two contacts it prints to scan."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

FORMAT = "Lantav Quotation"
QUOTATION = "Quotation"
ERPNEXT_FORMAT = "Quotation Classic"  # ERPNext sets it by itself when it is installed (erpnext/setup/install.py): nobody chose it
CHOICE = {"doc_type": QUOTATION, "doctype_or_field": "DocType", "property": "default_print_format"}
CONTACTS = [
	{"fieldname": "lantav_whatsapp", "label": "WhatsApp number", "fieldtype": "Data", "insert_after": "phone_no",
	 "module": "AMV Selling", "description": "Printed as a code to scan. Leave empty until the number is on WhatsApp."},
	{"fieldname": "lantav_instagram", "label": "Instagram name", "fieldtype": "Data", "insert_after": "lantav_whatsapp",
	 "module": "AMV Selling", "description": "Printed as a code to scan. Leave empty until the page is open."},
]

# the tab right after Details, filled by public/js/selling/preview.js
PREVIEW = [
	{"fieldname": "lantav_preview_tab", "label": "Preview", "fieldtype": "Tab Break", "insert_after": "pricing_rules",
	 "module": "AMV Selling", "print_hide": 1},
	{"fieldname": "lantav_preview", "label": "Preview", "fieldtype": "HTML", "insert_after": "lantav_preview_tab",
	 "module": "AMV Selling", "print_hide": 1},
]


def ensure_quotation_print():
	if frappe.db.exists("DocType", "Company"):
		create_custom_fields({"Company": CONTACTS}, update=True)
	if frappe.db.exists("DocType", QUOTATION):
		create_custom_fields({QUOTATION: PREVIEW}, update=True)
	ensure_default_format()


def ensure_default_format():
	"""The way ERPNext's own button "Set as Default" does it. Only the format ERPNext set by itself is replaced; another choice stays."""
	if not (frappe.db.exists("DocType", QUOTATION) and frappe.db.exists("Print Format", FORMAT)):
		return
	if frappe.db.get_value("Property Setter", CHOICE, "value") not in (None, "", ERPNEXT_FORMAT):
		return
	frappe.make_property_setter(
		{"doctype": QUOTATION, "doctype_or_field": "DocType", "property": "default_print_format", "value": FORMAT})
	frappe.clear_cache(doctype=QUOTATION)
