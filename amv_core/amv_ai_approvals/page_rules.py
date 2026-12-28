"""How an area's lists, page and menu line look (each module says what is in them). No database."""

import json

LINE = "Approvals"  # the line in every area's menu
ICON = "inbox"
OLD_GROUP_KEY = "amv_approvals"  # sandbox run 8 (28 Dec 2026) had a group with one line per list; its rows are replaced


def waiting_filter(waiting, ai_user):
	"""docstatus is the TEXT "0": a number 0 is dropped when a card is clicked (found 3 Dec 2026)."""
	dt = waiting.doctype
	if waiting.mark:
		field, value = waiting.mark
		return [[dt, field, "=", value, False]]
	return [[dt, "docstatus", "=", "0", False], [dt, "owner", "=", ai_user, False]]


def card_values(waiting, ai_user):
	"""The number that waits; a click opens the full list, where several can be approved together."""
	return {
		"label": waiting.label, "type": "Document Type", "document_type": waiting.doctype, "function": "Count",
		"filters_json": json.dumps(waiting_filter(waiting, ai_user)), "is_public": 1, "show_percentage_stats": 0, "color": "#ECAD4B",
	}


def page_values(area, waiting, ai_user):
	"""The area's page: the four numbers in one row, then the newest entries of each list (Frappe shows four)."""
	width = 12 // max(len(waiting), 1) if len(waiting) <= 4 else 3
	content = [{"id": "head", "type": "header", "data": {"text": f"<b>{area.page}</b>", "col": 12}}]
	content += [{"id": f"card{n}", "type": "number_card", "data": {"number_card_name": w.label, "col": width}}
	            for n, w in enumerate(waiting, 1)]
	content += [{"id": f"list{n}", "type": "quick_list", "data": {"quick_list_name": w.label, "col": 6}}
	            for n, w in enumerate(waiting, 1)]
	return {
		"label": area.page, "title": area.page, "public": 1, "type": "Workspace", "icon": ICON, "module": area.module,
		"content": json.dumps(content),
		"number_cards": [{"number_card_name": w.label, "label": w.label} for w in waiting],
		"quick_lists": [{"document_type": w.doctype, "label": w.label,
		                 "quick_list_filter": json.dumps(waiting_filter(w, ai_user))} for w in waiting],
	}


# ---------- the line in the area's menu ----------

def menu_line(area, before_key):
	"""One row of the site's layer over ERPNext's menu; the anchor says above which line it stands."""
	return {"added": 1, "item_type": "Workspace", "link_doctype": "Workspace", "link_to": area.page, "label": LINE, "icon": ICON,
	        "child": 0, "anchors": json.dumps([{"before": before_key}] if before_key else [])}


def is_ours(row, area):
	"""Our line, or a row of the first version. A change the owner made himself is never touched."""
	if not row.get("added"):
		return False
	return (row.get("link_to") == area.page or row.get("key") == OLD_GROUP_KEY
	        or row.get("label") in {w.label for w in area.waiting})


def merged_rows(present, line, area):
	"""The layer's rows with our line put in fresh. If the site's own rows carry no anchors, Frappe reads the layer as one full
	arrangement from top to bottom: our line then carries none either and simply comes first."""
	others = [row for row in present if not is_ours(row, area)]
	if any(row.get("anchors") is None for row in others):
		line = {k: v for k, v in line.items() if k != "anchors"}
	return [line, *others]
