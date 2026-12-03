"""The owner's "Approvals" home icon (owner 2 Dec 2026, Lantav 15 Apps Rule Book C3), built from the SAME table as the AI's rights
("AI Access" settings page): every row with "On Approvals" ticked gets its count cards and its links (owner 3 Dec 2026: "ai draft
and i approve").

Builds or updates: count cards (3 per entry type) -> dashboard page "Pending approvals" (Workspace "Approvals") -> left menu
(Workspace Sidebar "Approvals": dashboard link, Drafts for approval / To cancel / Amendments for approval, All entries, the settings
page) -> home icon "Approvals". Records of these names made by the old approvals-icon.sh are updated in place. The home icon is made
once and then left alone (if the owner hides it, it stays hidden). Cards of a removed type stay (unused); nothing is deleted.
"""

import json
from urllib.parse import quote

import frappe

from amv_core.amv_core.setup.constants import APPROVALS, DEFAULT_ICON, OLD_TEST_ICON

ICONS = {  # nicer icons for the common types; any other type uses its own DocType icon or a plain file icon
	"Capital Contribution": "arrow-down-from-line",
	"Journal Entry": "book-open",
	"Payment Entry": "banknote",
	"Purchase Invoice": "receipt",
	"Sales Invoice": "file-invoice",
	"Sales Order": "shopping-cart",
	"Purchase Order": "clipboard-list",
}


def route_of(doctype):
	return doctype.lower().replace(" ", "-")


def icon_of(doctype):
	return ICONS.get(doctype) or frappe.db.get_value("DocType", doctype, "icon") or DEFAULT_ICON


def sections(ai_user):
	"""(label, short, icon, list filter for the address bar, card filter builder)."""
	q_user = "owner=" + quote(ai_user, safe="")
	is_not_set = "amended_from=" + quote(json.dumps(["is", "not set"]), safe="")
	is_set = "amended_from=" + quote(json.dumps(["is", "set"]), safe="")
	tag = "_user_tags=" + quote(json.dumps(["like", "%To cancel%"]), safe="")
	# docstatus is the TEXT "0" / "1" in card filters: a number 0 is dropped when a card is clicked (found 3 Dec 2026)
	return (
		(
			"Drafts for approval", "Drafts", "file-pen", f"docstatus=0&{q_user}&{is_not_set}",
			lambda dt: [[dt, "docstatus", "=", "0", False], [dt, "owner", "=", ai_user, False],
			            [dt, "amended_from", "is", "not set", False]],
		),
		(
			"To cancel", "To cancel", "circle-x", f"docstatus=1&{tag}",
			lambda dt: [[dt, "docstatus", "=", "1", False], [dt, "_user_tags", "like", "%To cancel%", False]],
		),
		(
			"Amendments for approval", "Amendments", "file-diff", f"docstatus=0&{q_user}&{is_set}",
			lambda dt: [[dt, "docstatus", "=", "0", False], [dt, "owner", "=", ai_user, False],
			            [dt, "amended_from", "is", "set", False]],
		),
	)


def card_names(doctypes):
	return [f"{short} - {dt}" for _l, short, *_ in sections("x") for dt in doctypes]


def _upsert(doctype, name, values, new_only=None):
	"""new_only: values used only when the record is made (an existing record keeps them as they are)."""
	if frappe.db.exists(doctype, name):
		doc = frappe.get_doc(doctype, name)
		doc.update(values)
		doc.save(ignore_permissions=True)
		return "updated"
	frappe.get_doc({"doctype": doctype, **values, **(new_only or {})}).insert(ignore_permissions=True)
	return "made"


# A new Workspace needs a module (Frappe 16.62 makes it mandatory - 3 Dec 2026 the first live run failed here; the sandbox page
# was made under Frappe 16.29, which did not ask). standard 0 = a page of this site, not of an app's files: Frappe's migrate removes
# public STANDARD pages that have no file in an app, so a standard page would be deleted on every migrate.
APPROVALS_MODULE = "AMV Core"


def workspace_values(content, cards):
	"""(values set every time, values set only when the page is made) for the Approvals dashboard page."""
	values = {
		"label": APPROVALS, "title": APPROVALS, "public": 1, "type": "Workspace", "icon": "inbox",
		"content": json.dumps(content), "number_cards": [{"number_card_name": c, "label": c} for c in cards],
	}
	return values, {"module": APPROVALS_MODULE, "standard": 0}


def sidebar_values(items):
	return {"title": APPROVALS, "header_icon": "inbox", "standard": 0, "items": items}


def icon_values():
	return {"label": APPROVALS, "icon_type": "Link", "link_type": "Workspace Sidebar", "link_to": APPROVALS, "sidebar": APPROVALS,
	        "icon": "inbox", "standard": 0, "hidden": 0, "bg_color": "blue"}


def ensure_approvals(doctypes, ai_user):
	doctypes = [dt for dt in doctypes if frappe.db.exists("DocType", dt)]
	made, updated = [], 0
	cards, content = [], [{"id": "apphead0", "type": "header", "data": {"text": "<b>Pending approvals</b>", "col": 12}}]
	items = [{"type": "Link", "child": 0, "link_type": "Workspace", "link_to": APPROVALS, "label": "Pending approvals",
	          "icon": "layout-dashboard"}]
	n = 0
	for label, short, icon, list_query, card_filter in sections(ai_user):
		items.append({"type": "Section Break", "child": 0, "collapsible": 1, "label": label, "icon": icon})
		n += 1
		content.append({"id": f"apph{n}", "type": "header", "data": {"text": f"<b>{label}</b>", "col": 12}})
		for dt in doctypes:
			items.append({"type": "Link", "child": 1, "link_type": "URL", "label": dt, "icon": icon_of(dt),
			              "url": f"/desk/{route_of(dt)}?{list_query}"})
			card = f"{short} - {dt}"
			cards.append(card)
			r = _upsert("Number Card", card, {
				"label": card, "type": "Document Type", "document_type": dt, "function": "Count",
				"filters_json": json.dumps(card_filter(dt)), "is_public": 1, "show_percentage_stats": 0,
				"color": "#2490EF",
			})
			if r == "made":
				made.append(card)
			else:
				updated += 1
			n += 1
			content.append({"id": f"appc{n}", "type": "number_card", "data": {"number_card_name": card, "col": 3}})

	# "All entries": plain DocType links - ERPNext v16 keeps the Approvals menu open while an entry is shown only if the menu
	# has a DocType link to that entry type (found 2 Dec 2026)
	items.append({"type": "Section Break", "child": 0, "collapsible": 1, "label": "All entries", "icon": "list"})
	for dt in doctypes:
		items.append({"type": "Link", "child": 1, "link_type": "DocType", "link_to": dt, "label": dt, "icon": icon_of(dt)})
	items.append({"type": "Section Break", "child": 0, "collapsible": 1, "label": "Settings", "icon": "settings"})
	items.append({"type": "Link", "child": 1, "link_type": "DocType", "link_to": "AI Access Settings",
	              "label": "AI Access", "icon": "shield-lock"})

	report = [f"Approvals: {len(doctypes)} entry types, {len(cards)} count cards ({len(made)} new, {updated} updated)"]
	ws_values, ws_new = workspace_values(content, cards)
	report.append("Approvals dashboard " + _upsert("Workspace", APPROVALS, ws_values, new_only=ws_new))
	report.append("Approvals left menu " + _upsert("Workspace Sidebar", APPROVALS, sidebar_values(items)))
	if not frappe.db.exists("Desktop Icon", APPROVALS):
		frappe.get_doc({"doctype": "Desktop Icon", **icon_values()}).insert(ignore_permissions=True)
		report.append("Approvals home icon made")
	if frappe.db.exists("Desktop Icon", OLD_TEST_ICON) and not frappe.db.get_value("Desktop Icon", OLD_TEST_ICON, "hidden"):
		frappe.db.set_value("Desktop Icon", OLD_TEST_ICON, "hidden", 1)
		report.append(f"old test icon '{OLD_TEST_ICON}' hidden")
	return report
