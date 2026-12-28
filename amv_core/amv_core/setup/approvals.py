"""The owner's "Approvals" home icon (owner 2 Dec 2026, Lantav 15 Apps Rule Book C3), built from the SAME table as the AI's rights
("AI Access" settings page): every row with "On Approvals" ticked gets its count cards and its links (owner 3 Dec 2026: "ai draft
and i approve").

Builds or updates: module "Approvals" -> count cards (3 per entry type) -> dashboard page "Pending approvals" (Workspace
"Approvals", kept in module Approvals) -> left menu (Sidebar "Approvals": dashboard link, Drafts for approval / To cancel /
Amendments for approval, All entries, the settings page) -> home icon "Approvals". Records of these names made earlier by hand, by
Frappe's v16 conversion or by a one-time script are taken over and updated in place. The home icon is made once and then left alone
(if the owner hides it, it stays hidden). Cards of a removed type stay (unused); nothing is deleted.

0.4.2 (9 Dec 2026, issues 157 + 289): Frappe 16.62 shows the left menu from the NEW record type "Sidebar"; the old "Workspace
Sidebar" is an archive that nothing reads and that refuses every save outside a migrate ("is an archive of the previous navigation")
- 0.4.1 still wrote it, so saving the AI Access page failed and the menu could not change. Now: the old record is never touched; the
menu is written to Sidebar "Approvals" as a system step (the web form allows that record only in developer mode); the page always
sits in module "Approvals" (a NEW page on live once opened inside the AMV Core menu). Each part reports clearly if it fails.

0.6.0: Quotation, Sales Order and Sales Invoice are approved in ERPNext's Selling menu (selling.py) - here they keep only To cancel
and All entries.
"""

import json
from urllib.parse import quote

import frappe
from frappe.utils import strip_html

from amv_core.amv_core.setup.constants import (
	ACCESS_LOG,
	APPROVALS,
	DEFAULT_ICON,
	OLD_TEST_ICON,
	REQUEST,
	ROLE_GRANT,
	ROLE_KINDS,
	TYPE_KINDS,
)
from amv_core.amv_core.setup.selling_rules import SELLING_TYPES

ICONS = {  # nicer icons for the common types; any other type uses its own DocType icon or a plain file icon
	"Capital Contribution": "arrow-down-from-line",
	"Journal Entry": "book-open",
	"Payment Entry": "banknote",
	"Purchase Invoice": "receipt",
	"Sales Invoice": "file-text",  # 0.4.2: "file-invoice" is not in Frappe's icon set - the menu row showed no icon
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


def types_in(section, doctypes, in_selling):
	"""The entry types a section shows: selling types wait for approval in the Selling menu, not here."""
	if in_selling and section != "To cancel":
		return [dt for dt in doctypes if dt not in SELLING_TYPES]
	return list(doctypes)


def card_names(doctypes, in_selling=False):
	return [f"{short} - {dt}" for label, short, *_ in sections("x") for dt in types_in(label, doctypes, in_selling)]


def access_parts():
	"""0.5.0: the "Access requests" block - (menu label, icon, card name, card filter, list address) for entry types and roles."""
	out = []
	for label, icon, kinds in (("Entry types", "file-plus", TYPE_KINDS), ("Roles", "user-check", ROLE_KINDS)):
		in_kinds = ["in", list(kinds)]
		out.append((
			label, icon, f"Waiting - {label}",
			[[REQUEST, "status", "=", "Waiting", False], [REQUEST, "kind", "in", list(kinds), False]],
			f"/desk/{route_of(REQUEST)}?status=Waiting&kind=" + quote(json.dumps(in_kinds), safe=""),
		))
	return out


PRODUCTS_CARD = "Waiting - Products"
PRODUCTS_PAGE = "product-desk"


def products_part():
	"""0.6.0: how many products from the PIM wait - counted here, decided on the AMV Products page: (label, icon, card, filter, address)."""
	return ("Products to approve", "package", PRODUCTS_CARD,
	        [["AMV Product", "to_decide", "=", "1", False]], f"/desk/{PRODUCTS_PAGE}")


def settings_links():
	"""0.5.0: Settings block of the menu - (label, icon, link type, target). Plain DocType links: Frappe keeps the Approvals menu
	open while a record is shown only if the menu links to its type (found 2 Dec 2026; 0.5.0 run 1: a URL row opened the request
	inside the AMV Core menu)."""
	return (
		("AI Access", "shield-lock", "DocType", "AI Access Settings"),
		("AI roles now", "clock", "DocType", ROLE_GRANT),
		("Access history", "history", "DocType", ACCESS_LOG),
	)


ALL_REQUESTS = ("All requests", "list-checks", "DocType", REQUEST)  # 0.5.0 run 2: keeps a request open inside Approvals


def _upsert(doctype, name, values, new_only=None):
	"""new_only: values used only when the record is made (an existing record keeps them as they are)."""
	if frappe.db.exists(doctype, name):
		doc = frappe.get_doc(doctype, name)
		doc.update(values)
		doc.save(ignore_permissions=True)
		return "updated"
	frappe.get_doc({"doctype": doctype, **values, **(new_only or {})}).insert(ignore_permissions=True)
	return "made"


# A Workspace needs a module (Frappe 16.62 makes it mandatory - 3 Dec 2026 the first live run failed here; the sandbox page
# was made under Frappe 16.29, which did not ask). The module also decides which left menu opens with the page: 0.4.1 put a new page
# in "AMV Core", so live opened Approvals inside the AMV Core menu (issue 157). 0.4.2: the app makes its own module "Approvals"
# (custom, as the one made on both sites on 4 Dec) and keeps the page AND the menu in it on every apply.
# standard 0 = a page of this site, not of an app's files: Frappe's migrate removes public STANDARD pages that have no file in an
# app, so a standard page would be deleted on every migrate.
APPROVALS_MODULE = APPROVALS
MODULE_APP = "erpnext"  # the app name the 4 Dec module carries on both sites - a new site gets the same, so the sites compare equal

# every menu row is written in full, with the values Frappe's own conversion wrote on 3 Dec (so today's menu compares equal)
ROW_DEFAULTS = {"added": 0, "collapsible": 1, "hidden": 0, "indent": 0, "is_default_module": 0, "keep_closed": 0,
                "open_in_new_tab": 1, "show_arrow": 0}


def module_values():
	return {"module_name": APPROVALS_MODULE, "custom": 1, "app_name": MODULE_APP}


def workspace_values(content, cards):
	"""(values set every time, values set only when the page is made) for the Approvals dashboard page."""
	values = {
		"label": APPROVALS, "title": APPROVALS, "public": 1, "type": "Workspace", "icon": "inbox",
		"module": APPROVALS_MODULE,  # 0.4.2: every time, not only when made (issue 157)
		"content": json.dumps(content), "number_cards": [{"number_card_name": c, "label": c} for c in cards],
	}
	return values, {"standard": 0}


def sidebar_values(items):
	"""The left menu: Frappe 16.62's record type "Sidebar" (named by its title)."""
	return {"title": APPROVALS, "module": APPROVALS_MODULE, "header_icon": "inbox", "standard": 0,
	        "items": [{**ROW_DEFAULTS, **i} for i in items]}


def _save_menu(values):
	"""Sidebar "Approvals" made or updated as a SYSTEM step. Frappe 16.62 lets a Sidebar be saved outside developer mode only by a
	system step (its own flags: import, fixtures, migrate, install, patch) - the same way its v16 conversion made this record on
	3 Dec. The mark is set only around this one save and put back at once."""
	before = frappe.flags.in_patch
	frappe.flags.in_patch = True
	try:
		if frappe.db.exists("Sidebar", APPROVALS):
			doc = frappe.get_doc("Sidebar", APPROVALS)
			doc.update({k: v for k, v in values.items() if k != "items"})
			doc.set("items", [])
			for row in values["items"]:
				doc.append("items", row)
			doc.save(ignore_permissions=True)
			return "updated"
		frappe.get_doc({"doctype": "Sidebar", **values}).insert(ignore_permissions=True, ignore_links=True)
		return "made"
	finally:
		frappe.flags.in_patch = before


def _part(name, step):
	"""Run one part; if Frappe refuses it, say WHICH part and why (0.4.1 showed only Frappe's bare "Not Editable")."""
	try:
		return step()
	except Exception as e:
		reason = strip_html(str(e)) or type(e).__name__
		frappe.throw(f"Approvals: the {name} could not be saved - {reason}. Nothing was changed.",
		             title="Approvals not updated")


def icon_values():
	return {"label": APPROVALS, "icon_type": "Link", "link_type": "Workspace Sidebar", "link_to": APPROVALS, "sidebar": APPROVALS,
	        "icon": "inbox", "standard": 0, "hidden": 0, "bg_color": "blue"}


def ensure_approvals(doctypes, ai_user, in_selling=False):
	doctypes = [dt for dt in doctypes if frappe.db.exists("DocType", dt)]
	made, updated = [], 0
	cards, content = [], [{"id": "apphead0", "type": "header", "data": {"text": "<b>Pending approvals</b>", "col": 12}}]
	items = [{"type": "Link", "child": 0, "link_type": "Workspace", "link_to": APPROVALS, "label": "Pending approvals",
	          "icon": "layout-dashboard"}]
	n = 0
	# 0.5.0: "Access requests" first - what the AI asks for (entry types, roles), waiting for the owner
	if frappe.db.exists("DocType", REQUEST):
		items.append({"type": "Section Break", "child": 0, "collapsible": 1, "label": "Access requests", "icon": "key-round"})
		content.append({"id": "appreq", "type": "header", "data": {"text": "<b>Access requests</b>", "col": 12}})
		for label, icon, card, card_filter, url in access_parts():
			items.append({"type": "Link", "child": 1, "link_type": "URL", "label": label, "icon": icon, "url": url})
			r = _upsert("Number Card", card, {
				"label": card, "type": "Document Type", "document_type": REQUEST, "function": "Count",
				"filters_json": json.dumps(card_filter), "is_public": 1, "show_percentage_stats": 0, "color": "#ECAD4B",
			})
			if r == "made":
				made.append(card)
			else:
				updated += 1
			cards.append(card)
			n += 1
			content.append({"id": f"appr{n}", "type": "number_card", "data": {"number_card_name": card, "col": 6}})
		label, icon, _t, target = ALL_REQUESTS
		items.append({"type": "Link", "child": 1, "link_type": "DocType", "link_to": target, "label": label, "icon": icon})
	if frappe.db.exists("Page", PRODUCTS_PAGE) and frappe.db.exists("DocType", "AMV Product"):
		label, icon, card, card_filter, url = products_part()
		items.append({"type": "Section Break", "child": 0, "collapsible": 1, "label": "Products", "icon": icon})
		items.append({"type": "Link", "child": 1, "link_type": "URL", "label": label, "icon": icon, "url": url})
		content.append({"id": "appprod", "type": "header", "data": {"text": "<b>Products</b>", "col": 12}})
		r = _upsert("Number Card", card, {
			"label": card, "type": "Document Type", "document_type": "AMV Product", "function": "Count",
			"filters_json": json.dumps(card_filter), "is_public": 1, "show_percentage_stats": 0, "color": "#ECAD4B",
		})
		if r == "made":
			made.append(card)
		else:
			updated += 1
		cards.append(card)
		n += 1
		content.append({"id": f"appr{n}", "type": "number_card", "data": {"number_card_name": card, "col": 6}})
	for label, short, icon, list_query, card_filter in sections(ai_user):
		items.append({"type": "Section Break", "child": 0, "collapsible": 1, "label": label, "icon": icon})
		n += 1
		content.append({"id": f"apph{n}", "type": "header", "data": {"text": f"<b>{label}</b>", "col": 12}})
		for dt in types_in(label, doctypes, in_selling):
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
	for label, icon, link_type, target in settings_links():
		if frappe.db.exists("DocType", target):
			items.append({"type": "Link", "child": 1, "link_type": "DocType", "link_to": target, "label": label, "icon": icon})

	report = [f"Approvals: {len(doctypes)} entry types, {len(cards)} count cards ({len(made)} new, {updated} updated)"]
	if not frappe.db.exists("Module Def", APPROVALS_MODULE):
		_part("module", lambda: frappe.get_doc({"doctype": "Module Def", **module_values()}).insert(ignore_permissions=True))
		report.append(f"module {APPROVALS_MODULE} made")
	ws_values, ws_new = workspace_values(content, cards)
	report.append("Approvals dashboard " + _part(
		"dashboard page", lambda: _upsert("Workspace", APPROVALS, ws_values, new_only=ws_new)))
	# the old "Workspace Sidebar" Approvals is an archive (Frappe 16.62) - never written again, never deleted
	report.append("Approvals left menu " + _part("left menu", lambda: _save_menu(sidebar_values(items))))
	if not frappe.db.exists("Desktop Icon", APPROVALS):
		# Desktop Icon is itself marked old in Frappe 16.62 and still links to the archive type; a NEW site has no archived menu
		# record to link to, so links are not checked here (both of today's sites already have the icon and are left alone)
		_part("home icon", lambda: frappe.get_doc({"doctype": "Desktop Icon", **icon_values()}).insert(
			ignore_permissions=True, ignore_links=True))
		report.append("Approvals home icon made")
	if frappe.db.exists("Desktop Icon", OLD_TEST_ICON) and not frappe.db.get_value("Desktop Icon", OLD_TEST_ICON, "hidden"):
		frappe.db.set_value("Desktop Icon", OLD_TEST_ICON, "hidden", 1)
		report.append(f"old test icon '{OLD_TEST_ICON}' hidden")
	return report
