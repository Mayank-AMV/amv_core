"""ERPNext's own Quotation: the fields that hold the rows of one product together, and the check when it is saved."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt

from amv_core.amv_selling import parts_rules as rules
from amv_core.amv_selling.choose import accessories_of, records_of, with_all_links

MODULE = "AMV Selling"
AGAIN = "Remove its rows and choose it again with Choose product."


def set_fields():
	"""On every row. Filled by the window "Choose product", only read on the form; the print layout groups by them."""
	same = {"read_only": 1, "print_hide": 1, "module": MODULE}
	fields = [
		("lantav_set_section", "Put together with Choose product", "Section Break", {"collapsible": 1}),
		("lantav_set_name", "Full product", "Small Text", {}),
		("lantav_set_info", "Under the name", "Small Text", {}),
		("lantav_section_name", "Section", "Small Text", {}),
		("lantav_part_name", "Short name in its section", "Small Text", {}),
		("lantav_set_column", "", "Column Break", {}),
		("lantav_role", "This row is", "Select", {"options": "\n".join(["", rules.MAIN, rules.CHOSEN, rules.ACCESSORY])}),
		("lantav_set_qty", "Quantity of the full product", "Float", {}),
		("lantav_section_qty", "Quantity of the section", "Float", {}),
		("lantav_set_picture", "Picture of the full product", "Small Text", {"hidden": 1}),
		("lantav_set", "Product mark", "Data", {"hidden": 1}),
		("lantav_section", "Section mark", "Data", {"hidden": 1}),
	]
	out, after = [], "page_break"
	for name, label, kind, more in fields:
		out.append({"fieldname": name, "label": label, "fieldtype": kind, "insert_after": after, **same, **more})
		after = name
	return out


def ensure_set_fields():
	create_custom_fields({"Quotation Item": set_fields()}, update=True)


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
			             + (AGAIN if title else "Use the button Choose product."), title="Product not complete")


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
