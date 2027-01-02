"""Our own fields on ERPNext's Purchase Invoice, and the one receiving place every bill goes into. Runs after every migrate."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from amv_core.amv_buying.bill_rules import DISCOUNT_KINDS, ROLES, STATUSES

MODULE = "AMV Buying"
BILL, LINE = "Purchase Invoice", "Purchase Invoice Item"
NEW_ARRIVALS = "New arrivals"


def _row(fields, after, same):
	"""The fields one after the other, each standing behind the one before."""
	out = []
	for name, label, kind, more in fields:
		out.append({"fieldname": name, "label": label, "fieldtype": kind, "insert_after": after, "module": MODULE, "print_hide": 1, "no_copy": 1, **same, **more})
		after = name
	return out


def bill_fields():
	"""Printed = as it stands on the supplier's paper. A bill with a printed total is one of ours: the checks of bill.py count for it."""
	printed = {"hidden": 1, "non_negative": 1}
	return _row([
		("lantav_page_section", "", "Section Break", {"depends_on": "eval:doc.lantav_bill_total"}),
		("lantav_page", "Bill page", "HTML", {}),
		("lantav_bill_section", "From the supplier's bill", "Section Break", {"collapsible": 1}),
		("lantav_approval", "Approval", "Select", {"options": "\n" + "\n".join(STATUSES), "in_standard_filter": 1}),
		("lantav_sent_back", "Sent back because", "Small Text", {}),
		("lantav_received_on", "Date received", "Date", {"read_only": 0, "description": "The date of the bill, changed only when the goods came later."}),
		("lantav_bill_pdf", "Original bill (PDF)", "Attach", {"read_only": 0}),
		("lantav_irn", "E-invoice number (IRN)", "Data", {}),
		("lantav_gst_note", "GST adjusted", "Small Text", {}),
		("lantav_bill_cost", "Printed cost without GST", "Currency", printed),
		("lantav_bill_cgst", "Printed CGST", "Currency", printed),
		("lantav_bill_sgst", "Printed SGST", "Currency", printed),
		("lantav_bill_igst", "Printed IGST", "Currency", printed),
		("lantav_bill_total", "Printed total", "Currency", printed),
	], "amended_from", {"read_only": 1})


def line_fields():
	"""The price chain is frozen on the line: a new price list never changes an old bill. The three discounts are three fields, for the reports."""
	short = {"length": 60}
	return _row([
		("lantav_bill_section", "From the supplier's bill", "Section Break", {"collapsible": 1}),
		("lantav_role", "This item is", "Select", {"options": "\n" + "\n".join(ROLES)}),
		("lantav_belongs", "Product / accessory / part of", "Data", {}),
		("lantav_order_no", "Supplier's order number", "Data", short),
		("lantav_order_line", "Supplier's order line", "Data", short),
		("lantav_bill_words", "Item name on bill", "Small Text", {"read_only": 0, "description": "What the supplier calls it. Our own name stands in Stock and Selling."}),
		("lantav_bill_hsn", "HSN on the bill", "Data", short),
		("lantav_packets", "Packages", "Int", {}),
		("lantav_packet_codes", "Package codes", "Small Text", {}),
		("lantav_weight", "Weight on the bill (kg)", "Float", {}),
		("lantav_bill_column", "", "Column Break", {}),
		("lantav_mrp", "MRP each", "Currency", {}),
		("lantav_cpl", "CPL each", "Currency", {}),
		("lantav_cpl_from", "Price list from", "Date", {}),
		("lantav_discount_kind", "Discount", "Select", {"options": "\n" + "\n".join(DISCOUNT_KINDS)}),
		("lantav_dealer_price", "Dealer price each", "Currency", {}),
		("lantav_dealer_percent", "Dealer discount %", "Float", {"precision": "4"}),
		("lantav_extra_percent", "Extra discount %", "Float", {"precision": "4"}),
		("lantav_off_cpl", "Discount off CPL %", "Float", {"precision": "4"}),
		("lantav_bill_price", "Printed price each", "Currency", {}),
		("lantav_bill_percent", "Printed discount %", "Float", {"precision": "4"}),
		("lantav_bill_cost", "Printed cost without GST", "Currency", {}),
		("lantav_bill_cgst", "Printed CGST", "Currency", {}),
		("lantav_bill_sgst", "Printed SGST", "Currency", {}),
		("lantav_bill_igst", "Printed IGST", "Currency", {}),
		("lantav_bill_total", "Printed total with GST", "Currency", {}),
	], "page_break", {"read_only": 1})


def receiving_place(company, asked=None):
	"""Where the goods of a bill arrive: the place asked for when it is one of ours (its Warehouse Type is New arrivals), else the company's first one."""
	ours = frappe.get_all("Warehouse", filters={"warehouse_type": NEW_ARRIVALS, "company": company, "is_group": 0, "disabled": 0}, pluck="name", order_by="creation asc")
	if ours:
		return asked if asked in ours else ours[0]
	return frappe.db.get_value("Warehouse", {"warehouse_name": NEW_ARRIVALS, "company": company, "is_group": 0}, "name")


def ensure_receiving_places():
	"""One "New arrivals" per company, under the company's top place. An existing one is left as it is."""
	made = []
	for company in frappe.get_all("Company", filters={"is_group": 0}, pluck="name"):
		top = frappe.db.get_value("Warehouse", {"company": company, "is_group": 1, "parent_warehouse": ("in", ("", None))}, "name")
		if top and not receiving_place(company):
			frappe.get_doc({"doctype": "Warehouse", "warehouse_name": NEW_ARRIVALS, "company": company, "parent_warehouse": top}).insert(ignore_permissions=True)
			made.append(f"{company}: place {NEW_ARRIVALS} made")
	return made


def ensure_bill_fields():
	create_custom_fields({BILL: bill_fields(), LINE: line_fields()}, update=True)
	return ensure_receiving_places()
