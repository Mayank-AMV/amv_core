"""Makes the approvals page of every area the modules name (hooks.py) and its line "Approvals" in that area's menu.

Standard Frappe only: the page is a Workspace, the numbers are Number Cards, the lists are Quick Lists, and the menu line is kept in
the SITE's layer over ERPNext's menu (Custom Sidebar). ERPNext's own menu is never changed, so its updates keep working. Runs after
every migrate and on every save of the AI Access page, so each site gets the same.
"""

import frappe
from frappe.utils import strip_html

from amv_core.amv_ai_approvals.areas import all_areas
from amv_core.amv_ai_approvals.page_rules import card_values, menu_line, merged_rows, page_lines, page_values

LAYER = "Custom Sidebar"
SKIP = {"name", "parent", "parenttype", "parentfield", "doctype", "creation", "modified", "owner", "modified_by", "idx", "docstatus"}


def upsert(doctype, name, values, new_only=None):
	"""Make the record or bring it up to date. new_only: values used only when it is made (an existing record keeps its own)."""
	if frappe.db.exists(doctype, name):
		doc = frappe.get_doc(doctype, name)
		doc.update(values)
		doc.save(ignore_permissions=True)
		return "updated"
	frappe.get_doc({"doctype": doctype, **values, **(new_only or {})}).insert(ignore_permissions=True)
	return "made"


def site_layer(area):
	return frappe.db.get_value(LAYER, {"sidebar": area.menu, "user": ["in", ["", None]]}, "name")


def types_on_area_pages():
	"""The record types this site approves on an area's own page - so not on AI Approvals."""
	return {w.doctype for area in all_areas() if site_layer(area) and frappe.db.exists("Workspace", area.page) for w in area.waiting}


def _line_key(area):
	"""The name Frappe gives the menu line ours stands above; None if ERPNext ever drops it (ours then stands at the end)."""
	from frappe.desk.doctype.sidebar.sidebar import item_key

	for row in frappe.get_doc("Sidebar", area.menu).items:
		if row.link_to == area.above and not row.filters:
			return item_key(row)
	return None


def _save_line(area):
	name = site_layer(area)
	doc = frappe.get_doc(LAYER, name) if name else frappe.get_doc({"doctype": LAYER, "sidebar": area.menu, "user": ""})
	present = [{k: v for k, v in row.as_dict().items() if k not in SKIP} for row in doc.get("sidebar_items", [])]
	doc.set("sidebar_items", [])
	key = _line_key(area)
	for row in merged_rows(present, menu_line(area, key), area, page_lines(area, key)):
		doc.append("sidebar_items", row)
	doc.save(ignore_permissions=True)


def _save_area(area, ai_user):
	waiting = [w for w in area.waiting if frappe.db.exists("DocType", w.doctype)]
	for w in waiting:
		upsert("Number Card", w.label, card_values(w, ai_user))
	# standard 0 = a page of this site: Frappe's migrate removes public STANDARD pages that have no file in an app
	upsert("Workspace", area.page, page_values(area, waiting, ai_user), new_only={"standard": 0})
	_save_line(area)


def ensure_areas(ai_user):
	"""Report lines. If Frappe refuses an area, nothing of it stays, the others go on, and its types are shown on AI Approvals."""
	report = []
	for area in all_areas():
		if not (frappe.db.exists("DocType", LAYER) and frappe.db.exists("Sidebar", area.menu)):
			report.append(f"{area.page}: no menu {area.menu} on this site - left out")
			continue
		frappe.db.savepoint("amv_area")
		try:
			_save_area(area, ai_user)
			report.append(f"{area.page}: page and menu line updated")
		except Exception as e:
			frappe.db.rollback(save_point="amv_area")
			frappe.log_error(title=f"amv_core: {area.page} failed")
			report.append(f"{area.page}: FAILED - {strip_html(str(e)) or type(e).__name__} (see Error Log)")
	return report
