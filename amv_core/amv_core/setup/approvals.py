"""The owner's "Approvals" home icon (owner 2 Dec 2026, Lantav 15 Apps Rule Book C3), kept in the app instead of a per-site script.

Builds or updates: 12 count cards (3 sections x 4 entry types) -> dashboard page "Pending approvals" (Workspace "Approvals") ->
left menu (Workspace Sidebar "Approvals": dashboard link, Drafts for approval / To cancel / Amendments for approval, All entries)
-> home icon "Approvals". Existing records with these names (made by the old approvals-icon.sh) are updated in place. The home icon
is created once and then left alone (if the owner hides it, it stays hidden). Nothing is ever deleted; the 2 Dec test icon is hidden.
"""

import json
from urllib.parse import quote

import frappe

from amv_core.amv_core.setup.constants import AI_USER, APPROVAL_TYPES, APPROVALS, OLD_TEST_ICON


def _sections():
	"""(label, short, icon, list filter for the address bar, card filter builder)."""
	q_user = "owner=" + quote(AI_USER, safe="")
	is_not_set = "amended_from=" + quote(json.dumps(["is", "not set"]), safe="")
	is_set = "amended_from=" + quote(json.dumps(["is", "set"]), safe="")
	tag = "_user_tags=" + quote(json.dumps(["like", "%To cancel%"]), safe="")
	# docstatus is the TEXT "0" / "1" in card filters: a number 0 is dropped when a card is clicked (found 3 Dec 2026)
	return (
		(
			"Drafts for approval", "Drafts", "file-pen", f"docstatus=0&{q_user}&{is_not_set}",
			lambda dt: [[dt, "docstatus", "=", "0", False], [dt, "owner", "=", AI_USER, False],
			            [dt, "amended_from", "is", "not set", False]],
		),
		(
			"To cancel", "To cancel", "circle-x", f"docstatus=1&{tag}",
			lambda dt: [[dt, "docstatus", "=", "1", False], [dt, "_user_tags", "like", "%To cancel%", False]],
		),
		(
			"Amendments for approval", "Amendments", "file-diff", f"docstatus=0&{q_user}&{is_set}",
			lambda dt: [[dt, "docstatus", "=", "0", False], [dt, "owner", "=", AI_USER, False],
			            [dt, "amended_from", "is", "set", False]],
		),
	)


def _upsert(doctype, name, values):
	if frappe.db.exists(doctype, name):
		doc = frappe.get_doc(doctype, name)
		doc.update(values)
		doc.save(ignore_permissions=True)
		return "updated"
	frappe.get_doc({"doctype": doctype, **values}).insert(ignore_permissions=True)
	return "made"


def ensure_approvals():
	report = []
	types = [t for t in APPROVAL_TYPES if frappe.db.exists("DocType", t[0])]
	cards, content = [], [{"id": "apphead0", "type": "header", "data": {"text": "<b>Pending approvals</b>", "col": 12}}]
	items = [{"type": "Link", "child": 0, "link_type": "Workspace", "link_to": APPROVALS, "label": "Pending approvals",
	          "icon": "layout-dashboard"}]
	n = 0
	for label, short, icon, list_query, card_filter in _sections():
		items.append({"type": "Section Break", "child": 0, "collapsible": 1, "label": label, "icon": icon})
		n += 1
		content.append({"id": f"apph{n}", "type": "header", "data": {"text": f"<b>{label}</b>", "col": 12}})
		for dt, route, dt_icon in types:
			items.append({"type": "Link", "child": 1, "link_type": "URL", "label": dt, "icon": dt_icon,
			              "url": f"/desk/{route}?{list_query}"})
			card = f"{short} - {dt}"
			cards.append(card)
			report.append("card " + card + ": " + _upsert("Number Card", card, {
				"label": card, "type": "Document Type", "document_type": dt, "function": "Count",
				"filters_json": json.dumps(card_filter(dt)), "is_public": 1, "show_percentage_stats": 0,
				"color": "#2490EF",
			}))
			n += 1
			content.append({"id": f"appc{n}", "type": "number_card", "data": {"number_card_name": card, "col": 3}})

	# "All entries": plain DocType links - ERPNext v16 keeps the Approvals menu open while an entry is shown only if the menu
	# has a DocType link to that entry type (found 2 Dec 2026)
	items.append({"type": "Section Break", "child": 0, "collapsible": 1, "label": "All entries", "icon": "list"})
	for dt, _route, dt_icon in types:
		items.append({"type": "Link", "child": 1, "link_type": "DocType", "link_to": dt, "label": dt, "icon": dt_icon})

	report.append("dashboard: " + _upsert("Workspace", APPROVALS, {
		"label": APPROVALS, "title": APPROVALS, "public": 1, "type": "Workspace", "icon": "inbox",
		"content": json.dumps(content), "number_cards": [{"number_card_name": c, "label": c} for c in cards],
	}))
	report.append("left menu: " + _upsert("Workspace Sidebar", APPROVALS, {
		"title": APPROVALS, "header_icon": "inbox", "standard": 0, "items": items,
	}))

	if not frappe.db.exists("Desktop Icon", APPROVALS):
		frappe.get_doc({
			"doctype": "Desktop Icon", "label": APPROVALS, "icon_type": "Link", "link_type": "Workspace Sidebar",
			"link_to": APPROVALS, "sidebar": APPROVALS, "icon": "inbox", "standard": 0, "hidden": 0, "bg_color": "blue",
		}).insert(ignore_permissions=True)
		report.append("home icon: made")
	else:
		report.append("home icon: exists - left as it is")

	if frappe.db.exists("Desktop Icon", OLD_TEST_ICON) and not frappe.db.get_value("Desktop Icon", OLD_TEST_ICON, "hidden"):
		frappe.db.set_value("Desktop Icon", OLD_TEST_ICON, "hidden", 1)
		report.append(f"old test icon '{OLD_TEST_ICON}': hidden")
	return report
