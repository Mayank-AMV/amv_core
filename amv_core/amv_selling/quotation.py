"""ERPNext's own Quotation: the place of our quotation page, the fields that hold the rows of one product together, and the checks on saving."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt

from amv_core.amv_selling import parts_rules as rules
from amv_core.amv_selling.choose import accessories_of, records_of, with_all_links

MODULE = "AMV Selling"
HIDDEN = {"hidden": 1, "read_only": 1, "no_copy": 1, "print_hide": 1}
# the page is drawn by public/js/selling/quotation_page.js, right under ERPNext's own customer block
PAGE = [
	{"fieldname": "lantav_design", "label": "Design", "fieldtype": "Data", "insert_after": "valid_till", "module": MODULE, "print_hide": 1,
	 "description": "The design this quotation belongs to. Only for us, it is not printed."},
	# options for one customer (amv_selling/options.py); no_copy: a plain duplicate of a quotation is not an option
	{"fieldname": "lantav_options", "label": "Options that belong together", "fieldtype": "Data", "insert_after": "lantav_design", "module": MODULE, **HIDDEN, "search_index": 1},
	{"fieldname": "lantav_option_no", "label": "Option number", "fieldtype": "Int", "insert_after": "lantav_options", "module": MODULE, **HIDDEN},
	{"fieldname": "lantav_chosen", "label": "Chosen by the customer", "fieldtype": "Check", "insert_after": "lantav_option_no", "module": MODULE, **HIDDEN},
	# the curation sheet an option was made from (amv_selling/curations.py)
	{"fieldname": "lantav_curation", "label": "Curation", "fieldtype": "Data", "insert_after": "lantav_chosen", "module": MODULE, **HIDDEN},
	{"fieldname": "lantav_curation_file", "label": "Curation sheet", "fieldtype": "Data", "insert_after": "lantav_curation", "module": MODULE, **HIDDEN},
	{"fieldname": "lantav_page_section", "label": "", "fieldtype": "Section Break", "insert_after": "amended_from", "module": MODULE, "print_hide": 1},
	{"fieldname": "lantav_page", "label": "Quotation page", "fieldtype": "HTML", "insert_after": "lantav_page_section", "module": MODULE, "print_hide": 1},
]
AGAIN = "Remove it and add it again under Add a product."


def set_fields():
	"""On every row. Filled by the quotation page, only read on the form; the print layout groups by them."""
	same = {"read_only": 1, "print_hide": 1, "module": MODULE}
	fields = [
		("lantav_set_section", "Put together on the quotation page", "Section Break", {"collapsible": 1}),
		("lantav_set_name", "Full product", "Small Text", {}),
		("lantav_set_info", "Under the name", "Small Text", {}),
		("lantav_section_name", "Section", "Small Text", {}),
		("lantav_part_name", "Short name in its section", "Small Text", {}),
		("lantav_set_column", "", "Column Break", {}),
		("lantav_role", "This row is", "Select", {"options": "\n".join(["", rules.MAIN, rules.CHOSEN, rules.ACCESSORY])}),
		("lantav_set_qty", "Quantity of the full product", "Float", {}),
		("lantav_section_qty", "Quantity of the section", "Float", {}),
		("lantav_set_picture", "Picture of the full product", "Small Text", {"hidden": 1}),
		("lantav_set_reference", "Picture only for reference", "Check", {"hidden": 1}),
		("lantav_set", "Product mark", "Data", {"hidden": 1}),
		("lantav_section", "Section mark", "Data", {"hidden": 1}),
	]
	out, after = [], "page_break"
	for name, label, kind, more in fields:
		out.append({"fieldname": name, "label": label, "fieldtype": kind, "insert_after": after, **same, **more})
		after = name
	return out


def ensure_set_fields():
	# the same on the order: ERPNext carries fields of the same name over, so a product and its parts stay together there
	create_custom_fields({"Quotation": PAGE, "Quotation Item": set_fields(), "Sales Order Item": set_fields()}, update=True)


def check_discount(doc, method=None):
	"""One discount at a time, on the whole quotation or per product, and before GST."""
	if not flt(doc.discount_amount):
		return
	if any(flt(r.discount_amount) > 0 for r in doc.items):
		frappe.throw("There is a discount on the whole quotation and one on a product. Keep only one of them.", title="Two discounts")
	if doc.apply_discount_on != "Net Total":
		frappe.throw("The discount has to be taken off before GST: set Apply Additional Discount On to Net Total.", title="Discount")


def keep_submitted(doc, method=None):
	"""ERPNext's own Update Items would change a submitted quotation without a new version."""
	if doc.flags.ignore_validate_update_after_submit:
		frappe.throw("A submitted quotation is not changed. Press Revise: it makes the next version.", title="Use Revise")


def check_products(doc, method=None):
	"""Refuses a compulsory part that is missing, a part that does not fit or stands alone, and a code the brand has not confirmed."""
	rows = [r for r in doc.items if r.item_code]
	recs = records_of({r.item_code for r in rows})
	if not recs:
		return
	by_id = with_all_links({r["id"]: r for r in recs.values()})
	groups = {}
	for row in rows:
		if row.get("lantav_set") or row.item_code in recs:
			groups.setdefault(row.get("lantav_set") or row.name or f"row {row.idx}", []).append(row)
	accessories = accessories_of([r["id"] for r in recs.values()]) if any(rules.is_accessory(r) for r in recs.values()) else []
	for group in groups.values():
		try:
			_check(group, recs, by_id, accessories)
		except rules.NotPossible as e:
			title = group[0].get("lantav_set_name")
			frappe.throw(f"Row {group[0].idx}: {title + ' - ' if title else ''}{e}. "
			             + (AGAIN if title else "Use the steps under Add a product."), title="Product not complete")


def _check(group, recs, by_id, accessories):
	sections = {}
	for row in group:
		if row.item_code not in recs:
			raise rules.NotPossible(f"{row.item_name or row.item_code} is not from the product list")
		wanted = (flt(row.get("lantav_set_qty")) or 1) * (flt(row.get("lantav_section_qty")) or 1)
		if row.get("lantav_set") and flt(row.qty) != wanted:
			raise rules.NotPossible(f"{row.item_name}: quantity {row.qty:g}, but the product needs {wanted:g}")
		sections.setdefault(row.get("lantav_section") or "", []).append(row)
	for mark, rows in sections.items():
		rules.arrange([recs[r.item_code]["id"] for r in rows], by_id, accessories, alone=bool(mark))
