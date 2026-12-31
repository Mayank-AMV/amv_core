"""An item whose code or price is still to be confirmed may stand on a quotation, never on an order or an invoice (owner 14 and 29 Dec 2026)."""

import frappe
from frappe import _
from frappe.utils import escape_html

from amv_core.amv_products.missing import lines_that_stop
from amv_core.amv_products.store import PRODUCT

SELLING = ("Sales Order", "Sales Invoice")  # these need our price as well; a purchase order only the code


def open_lines(doc, selling):
	codes = [r.item_code for r in doc.items if r.item_code]
	found = frappe.get_all("Item", filters={"name": ("in", codes or [""]), "lantav_id": ("is", "set")}, fields=["name", "lantav_id", "lantav_supply_status"], limit_page_length=0)
	notes = dict(frappe.get_all(PRODUCT, filters={"item": ("in", codes or [""])}, fields=["item", "lantav_note"], as_list=True, limit_page_length=0))
	return lines_that_stop(doc.items, {i.name: {**i, "lantav_note": notes.get(i.name)} for i in found}, selling)


def check(doc, method=None):
	if doc.get("is_return"):
		return
	if lines := open_lines(doc, doc.doctype in SELLING):
		words = "".join(f"<li>{escape_html(name)}: {why}</li>" for name, why in lines)
		frappe.throw(_("These products may stand on a quotation, but not on an order or invoice yet:") + f"<ul>{words}</ul>"
		             + _("Ask the brand; once the answer is in, save again."), title=_("To be confirmed"))