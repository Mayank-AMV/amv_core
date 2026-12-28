"""Our quotation layout (print_format/lantav_quotation): offered first on Quotation, and the two contacts it prints to scan."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

FORMAT = "Lantav Quotation"
QUOTATION = "Quotation"
CHOICE = {"doc_type": QUOTATION, "doctype_or_field": "DocType", "property": "default_print_format"}
CONTACTS = [
	{"fieldname": "lantav_whatsapp", "label": "WhatsApp number", "fieldtype": "Data", "insert_after": "phone_no",
	 "module": "AMV Selling", "description": "Printed as a code to scan. Leave empty until the number is on WhatsApp."},
	{"fieldname": "lantav_instagram", "label": "Instagram name", "fieldtype": "Data", "insert_after": "lantav_whatsapp",
	 "module": "AMV Selling", "description": "Printed as a code to scan. Leave empty until the page is open."},
]


def ensure_quotation_print():
	if frappe.db.exists("DocType", "Company"):
		create_custom_fields({"Company": CONTACTS}, update=True)
	ensure_default_format()


def ensure_default_format():
	"""Once, the way ERPNext's own button "Set as Default" does it. A site that already chose another format keeps its choice."""
	if not (frappe.db.exists("DocType", QUOTATION) and frappe.db.exists("Print Format", FORMAT)):
		return
	if frappe.db.exists("Property Setter", CHOICE):
		return
	frappe.make_property_setter(
		{"doctype": QUOTATION, "doctype_or_field": "DocType", "property": "default_print_format", "value": FORMAT})
	frappe.clear_cache(doctype=QUOTATION)
