"""AMV Products - runs after every migrate: our own fields on Item, the price list MRP, and the roles "PIM Feed" and "Price Feed".

Safe to run any number of times. A failure is printed and logged but does not stop the migrate (as the other set-up steps).
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.core.page.permission_manager.permission_manager import remove as take_back_right

from amv_core.amv_products.rules import APPROVAL_STATUSES, HSN_STATUSES, KINDS, PRICE_STATUSES, SUPPLY_STATUSES

MODULE = "AMV Products"
ROLE = "PIM Feed"
ROLES = (ROLE, "Price Feed")  # each may only call its door in feed.py; neither has a right on any record
OLD_READS = ("Item", "Item Price", "Item Group", "Brand")  # the first sandbox run gave PIM Feed these to read; not needed any more
MRP = "MRP"


def _select(options):
	return "\n" + "\n".join(options)


def item_fields():
	"""In this order, in one block of the Item form. All are only read on the form: the feed fills them, and the owner
	decides approval and HSN on the AMV Products page, so every decision is in the history."""
	read = {"read_only": 1, "no_copy": 1, "module": MODULE}
	return [
		{"fieldname": "lantav_product_section", "label": "From the PIM", "fieldtype": "Section Break",
		 "insert_after": "description", "module": MODULE},
		{"fieldname": "lantav_id", "label": "Our own ID", "fieldtype": "Data", "unique": 1, "in_standard_filter": 1,
		 "insert_after": "lantav_product_section", "description": "Links this item to the PIM. Never changes.", **read},
		{"fieldname": "lantav_supply_status", "label": "Supply status", "fieldtype": "Select", "options": _select(SUPPLY_STATUSES),
		 "in_standard_filter": 1, "insert_after": "lantav_id", **read},
		{"fieldname": "lantav_approval", "label": "Approval", "fieldtype": "Select", "options": _select(APPROVAL_STATUSES),
		 "in_standard_filter": 1, "insert_after": "lantav_supply_status",
		 "description": "Decided on the AMV Products page.", **read},
		{"fieldname": "lantav_product_column", "fieldtype": "Column Break", "insert_after": "lantav_approval",
		 "module": MODULE},
		{"fieldname": "lantav_hsn_status", "label": "HSN status", "fieldtype": "Select", "options": _select(HSN_STATUSES),
		 "in_standard_filter": 1, "insert_after": "lantav_product_column",
		 "description": "Confirmed = checked with the brand's purchase invoice, Set by hand = typed by the owner; the feed then leaves it alone.", **read},
		{"fieldname": "lantav_price_status", "label": "Price status", "fieldtype": "Select", "options": _select(PRICE_STATUSES),
		 "insert_after": "lantav_hsn_status", **read},
		{"fieldname": "lantav_source_note", "label": "HSN and price taken from", "fieldtype": "Small Text",
		 "insert_after": "lantav_price_status", **read},
		{"fieldname": "lantav_place_section", "label": "Place in the PIM", "fieldtype": "Section Break",
		 "insert_after": "lantav_source_note", "module": MODULE},
		{"fieldname": "lantav_division", "label": "Division", "fieldtype": "Data", "insert_after": "lantav_place_section",
		 "description": "Then category, type (= item group) and product. Corrected at the source, never here.", **read},
		{"fieldname": "lantav_category", "label": "Category", "fieldtype": "Data", "insert_after": "lantav_division", **read},
		{"fieldname": "lantav_range", "label": "Range", "fieldtype": "Data", "in_standard_filter": 1, "insert_after": "lantav_category",
		 "description": "Products of one design, whatever their type. Empty where a product stands alone.", **read},
		{"fieldname": "lantav_product", "label": "Product", "fieldtype": "Data", "in_standard_filter": 1,
		 "insert_after": "lantav_range", **read},
		{"fieldname": "lantav_place_column", "fieldtype": "Column Break", "insert_after": "lantav_product", "module": MODULE},
		{"fieldname": "lantav_variant", "label": "Variant", "fieldtype": "Data", "insert_after": "lantav_place_column", **read},
		{"fieldname": "lantav_colour", "label": "Colour", "fieldtype": "Data", "insert_after": "lantav_variant", **read},
		{"fieldname": "lantav_kind", "label": "Kind", "fieldtype": "Select", "options": _select(KINDS),
		 "insert_after": "lantav_colour", **read},
	]


def _ensure_module():
	if not frappe.db.exists("Module Def", MODULE):
		frappe.get_doc({"doctype": "Module Def", "module_name": MODULE, "app_name": "amv_core"}).insert(ignore_permissions=True)


def _ensure_mrp():
	if not frappe.db.exists("Price List", MRP):
		frappe.get_doc({"doctype": "Price List", "price_list_name": MRP, "currency": "INR", "selling": 1, "buying": 0,
		                "enabled": 1}).insert(ignore_permissions=True)


def _ensure_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 0}).insert(ignore_permissions=True)
	for doctype in OLD_READS:
		if frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": ROLE}):
			take_back_right(doctype, ROLE, 0)


def run():
	try:
		_ensure_module()
		create_custom_fields({"Item": item_fields()}, update=True)
		_ensure_mrp()
		_ensure_roles()
		frappe.clear_cache()
		frappe.db.commit()
		print("amv_core after_migrate - PIM fields on Item, price list MRP, roles PIM Feed + Price Feed: OK")
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title="amv_core after_migrate: AMV Products failed")
		print("amv_core after_migrate - AMV Products: FAILED (see Error Log)")
