"""AMV Products - everything the Products page can do. Only the owner (System Manager) may call it; the AI's user never may.

Nothing is stored twice: approving, HSN and price change ERPNext's own Item and Item Price. What a product IS (name, size, colour,
code) is not changed here: "Suggest a correction" writes a line, the product folder is corrected and the feed brings it back.
"""

import json

import frappe
from frappe import _
from frappe.utils import now_datetime, strip_html, today

from amv_core.amv_core.setup.ai_requests import ai_user
from amv_core.amv_products import notes
from amv_core.amv_products.rules import (
	APPROVAL_APPROVED,
	APPROVAL_OFF,
	APPROVAL_WAITING,
	HSN_CONFIRMED,
	HSN_STATUSES,
	PLACE,
	PRICE_LISTS,
	FeedError,
	browse,
	check_price,
	clean_hsn,
	clean_reason,
	current_price,
	line_state,
	plan_price,
	price_story,
	reasons_to_look,
	run_state,
)

FIELDS = ("name", "item_code", "item_name", "item_group", "gst_hsn_code", "disabled", "lantav_id", "lantav_hsn_status",
          "lantav_supply_status", "lantav_price_status", "lantav_source_note", "lantav_approval", "brand", *PLACE)
SHOW = 200  # rows per table on the page
AT_ONCE = 50  # products per approve call; the page sends more in several calls


def _owner_only():
	frappe.only_for("System Manager")
	if frappe.session.user == ai_user():
		frappe.throw(_("Only the owner decides here, never the AI"), frappe.PermissionError)


def _refuse(error):
	frappe.throw(str(error), title=_("Products"))


def _item(name):
	row = frappe.db.get_value("Item", name, FIELDS, as_dict=True)
	if not row:
		raise FeedError(f"item {name} is not in ERPNext")
	if not row.lantav_id:
		raise FeedError(f"item {name} did not come from the PIM - change it in the Item list")
	return row


def _prices(items):
	"""{item: {"basic": rate, "mrp": rate}} as they count today."""
	kinds = {price_list: kind for kind, price_list in PRICE_LISTS.items()}
	rows = {}
	if items:
		for r in frappe.get_all("Item Price", filters={"item_code": ("in", items), "price_list": ("in", list(kinds))},
		                        fields=["item_code", "price_list", "price_list_rate as rate", "valid_from"], limit_page_length=0):
			rows.setdefault(r.item_code, {}).setdefault(kinds[r.price_list], []).append(r)
	return {item: {kind: current_price(r, today()) for kind, r in by_kind.items()} for item, by_kind in rows.items()}


def _waiting(names=None):
	"""Products waiting for the owner, each with today's prices and the reasons to look at it."""
	filters = {"lantav_id": ("is", "set"), "disabled": 1, "lantav_approval": APPROVAL_WAITING}
	if names is not None:
		filters["name"] = ("in", names)
	rows = frappe.get_all("Item", filters=filters, fields=list(FIELDS), order_by="item_group, item_name", limit_page_length=0)
	prices = _prices([r.name for r in rows])
	for r in rows:
		price = prices.get(r.name, {})
		r.basic, r.mrp = price.get("basic"), price.get("mrp")
		r.reasons = reasons_to_look(r, r.basic, r.mrp)
	return rows


@frappe.whitelist()
def overview(item_group=None):
	_owner_only()
	waiting = _waiting()
	groups = {}
	for r in waiting:
		g = groups.setdefault(r.item_group, {"item_group": r.item_group, "clean": 0, "look": 0})
		g["look" if r.reasons else "clean"] += 1
	shown = [r for r in waiting if not item_group or r.item_group == item_group]
	clean = [r for r in shown if not r.reasons]
	look = [r for r in shown if r.reasons]
	from_pim = {"lantav_id": ("is", "set")}
	return {
		"counts": {
			"clean": sum(g["clean"] for g in groups.values()),
			"look": sum(g["look"] for g in groups.values()),
			"hsn": frappe.db.count("Item", {**from_pim, "lantav_hsn_status": ("!=", HSN_CONFIRMED)}),
			"approved": frappe.db.count("Item", {**from_pim, "disabled": 0}),
		},
		"groups": sorted(groups.values(), key=lambda g: g["item_group"]),
		"clean": clean[:SHOW], "clean_total": len(clean),
		"look": look[:SHOW], "look_total": len(look),
		"open": frappe.get_all(notes.LOG, filters={"status": "Open"}, order_by="logged_on desc", limit_page_length=SHOW,
		                       fields=["name", "kind", "item", "lantav_id", "detail", "logged_on"]),
		"open_total": frappe.db.count(notes.LOG, {"status": "Open"}),
		"run": _last_run(),
	}


def _from_pim(item_group=None):
	filters = {"lantav_id": ("is", "set")}
	if item_group:
		filters["item_group"] = item_group
	return frappe.get_all("Item", filters=filters, fields=list(FIELDS), order_by="item_group, item_name", limit_page_length=0)


def _types():
	return sorted({r.item_group for r in _from_pim()})


@frappe.whitelist()
def browse_view(path=None):
	"""The tree brand > division > category > type > product > variant, colour, code: one step of it, only for looking."""
	_owner_only()
	path = json.loads(path) if isinstance(path, str) and path else path or []
	if not isinstance(path, list) or not all(isinstance(p, str) for p in path):
		_refuse("This place in the tree cannot be read")
	try:
		entries = browse(_from_pim(), path)
	except FeedError as e:
		_refuse(e)
	rows = [r for e in entries for r in e.get("rows", [])]
	prices = _prices([r.name for r in rows])
	for r in rows:
		r.update({"state": line_state(r), "basic": None, "mrp": None, **prices.get(r.name, {})})
	return {"path": path, "entries": entries}


@frappe.whitelist()
def hsn_view(hsn=None, status=None):
	"""Every HSN in use with its types and how sure it is; below it the products, of one HSN and / or one status."""
	_owner_only()
	items = _from_pim()
	codes = {}
	for r in items:
		c = codes.setdefault(r.gst_hsn_code or "", {"hsn": r.gst_hsn_code or "", "types": set(), "items": 0, **dict.fromkeys(HSN_STATUSES, 0)})
		c["types"].add(r.item_group)
		c["items"] += 1
		if r.lantav_hsn_status in HSN_STATUSES:
			c[r.lantav_hsn_status] += 1
	shown = [r for r in items if (not hsn or r.gst_hsn_code == hsn) and (not status or r.lantav_hsn_status == status)]
	return {"codes": [{**c, "types": sorted(c["types"])} for _hsn, c in sorted(codes.items())], "items": shown[:SHOW], "total": len(shown)}


@frappe.whitelist()
def prices_view(item_group=None):
	"""Price before GST and MRP of every product: today's with its date, the one before it and the next one coming."""
	_owner_only()
	items = _from_pim(item_group)
	kinds = {price_list: kind for kind, price_list in PRICE_LISTS.items()}
	rows = {}
	shown = items[:SHOW]
	if shown:
		for r in frappe.get_all("Item Price", filters={"item_code": ("in", [i.name for i in shown]), "price_list": ("in", list(kinds))},
		                        fields=["item_code", "price_list", "price_list_rate as rate", "valid_from"], limit_page_length=0):
			rows.setdefault((r.item_code, kinds[r.price_list]), []).append(r)
	for i in shown:
		for kind in PRICE_LISTS:
			i[kind] = price_story(rows.get((i.name, kind), []), today())
	return {"types": _types(), "items": shown, "total": len(items)}


def _last_run():
	rows = frappe.get_all(notes.RUN, order_by="started_on desc", limit_page_length=1,
	                      fields=["name", "started_on", "last_line_on", "finished_on", "expected", *notes.COUNTERS])
	if not rows:
		return None
	return {**rows[0], "state": run_state(rows[0], now_datetime())}


@frappe.whitelist(methods=["POST"])
def approve(items, looked=0):
	"""Switch waiting products on. looked = 0: only clean ones pass (the whole-type button); 1: the owner looked at this one."""
	_owner_only()
	names = json.loads(items) if isinstance(items, str) else items
	if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names):
		_refuse("Choose at least one product")
	if len(names) > AT_ONCE:
		_refuse(f"At most {AT_ONCE} products in one call")
	looked = frappe.utils.cint(looked)
	if looked and len(names) > 1:
		_refuse("Products that need a look are approved one at a time")
	waiting = {r.name: r for r in _waiting(names)}
	done, refused = [], []
	for name in dict.fromkeys(names):
		row = waiting.get(name)
		if not row:
			refused.append({"item": name, "why": "not waiting any more"})
			continue
		if row.reasons and not looked:
			refused.append({"item": name, "why": ", ".join(row.reasons)})
			continue
		frappe.db.savepoint("amv_approve")
		try:
			_switch(name, 0, APPROVAL_APPROVED)
			detail = "Looked at: " + ", ".join(row.reasons) if row.reasons else "Clean"
			notes.note("Approved", detail, name, row.lantav_id)
			done.append(name)
		except frappe.ValidationError as e:
			frappe.db.rollback(save_point="amv_approve")
			frappe.clear_messages()
			refused.append({"item": name, "why": strip_html(str(e)) or type(e).__name__})
	return {"approved": done, "refused": refused}


def _switch(name, disabled, status):
	doc = frappe.get_doc("Item", name)
	doc.update({"disabled": disabled, "lantav_approval": status})
	doc.save(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def switch_off(item, reason):
	_owner_only()
	try:
		row, reason = _item(item), clean_reason(reason)
	except FeedError as e:
		_refuse(e)
	_switch(row.name, 1, APPROVAL_OFF)
	notes.note("Switched off", reason, row.name, row.lantav_id)
	return {"item": row.name}


@frappe.whitelist(methods=["POST"])
def wait_again(item, reason):
	"""A switched-off product goes back among those waiting; it is not switched on by this."""
	_owner_only()
	try:
		row, reason = _item(item), clean_reason(reason)
		if row.lantav_approval != APPROVAL_OFF or not row.disabled:
			raise FeedError(f"{row.name} is not switched off")
	except FeedError as e:
		_refuse(e)
	_switch(row.name, 1, APPROVAL_WAITING)
	notes.note("Waiting again", reason, row.name, row.lantav_id)
	return {"item": row.name}


@frappe.whitelist(methods=["POST"])
def confirm_hsn(item, hsn, reason, replace=0):
	"""Compare with the brand's bill. Same = confirmed. Different = nothing changes until the owner says replace."""
	_owner_only()
	try:
		row, hsn, reason = _item(item), clean_hsn(hsn), clean_reason(reason, "number of the bill")
		if not frappe.db.exists("GST HSN Code", hsn):
			raise FeedError(f"HSN {hsn} is not in ERPNext's list - check the digits")
	except FeedError as e:
		_refuse(e)
	ours = row.gst_hsn_code
	if hsn != ours and not frappe.utils.cint(replace):
		return {"result": "different", "ours": ours, "bill": hsn}
	doc = frappe.get_doc("Item", row.name)
	doc.update({"gst_hsn_code": hsn, "lantav_hsn_status": HSN_CONFIRMED})
	doc.save(ignore_permissions=True)
	if hsn == ours:
		notes.note("HSN confirmed", f"{hsn} - bill: {reason}", row.name, row.lantav_id)
		return {"result": "confirmed", "ours": ours, "bill": hsn}
	notes.note("HSN replaced", f"{ours} -> {hsn} - bill: {reason}", row.name, row.lantav_id)
	return {"result": "replaced", "ours": ours, "bill": hsn}


@frappe.whitelist(methods=["POST"])
def add_price(item, kind, rate, valid_from, reason):
	"""A new dated row; the old one stays. An older date than the item's newest price is refused."""
	_owner_only()
	try:
		row, reason = _item(item), clean_reason(reason)
		price = check_price({"kind": kind, "rate": frappe.utils.flt(rate), "valid_from": valid_from})
		rows = frappe.get_all("Item Price", filters={"item_code": row.name, "price_list": price["price_list"]},
		                      fields=["price_list_rate as rate", "valid_from"])
		plan = plan_price(rows, price)
		if plan == "same":
			raise FeedError(f"{price['price_list']} is {price['rate']:.2f} already")
		if plan != "add":
			newest = max(str(r.valid_from or "") for r in rows)
			raise FeedError(f"{price['price_list']}: choose a date after {newest}, the date of the present price")
	except FeedError as e:
		_refuse(e)
	unit = frappe.db.get_value("Item", row.name, "stock_uom")
	frappe.get_doc({"doctype": "Item Price", "item_code": row.name, "price_list": price["price_list"], "uom": unit,
	                "price_list_rate": price["rate"], "valid_from": price["valid_from"]}).insert(ignore_permissions=True)
	notes.note("Price added", f"{price['price_list']} {price['rate']:.2f} from {price['valid_from']} - {reason}", row.name, row.lantav_id)
	return {"item": row.name}


@frappe.whitelist(methods=["POST"])
def suggest_correction(item, text):
	_owner_only()
	try:
		row, text = _item(item), clean_reason(text, "correction")
	except FeedError as e:
		_refuse(e)
	return {"note": notes.note(notes.CORRECTION, text, row.name, row.lantav_id)}


@frappe.whitelist(methods=["POST"])
def close_note(name, answer):
	_owner_only()
	if frappe.db.get_value(notes.LOG, name, "status") != "Open":
		_refuse("This line is closed already")
	try:
		notes.close(name, clean_reason(answer, "answer"))
	except FeedError as e:
		_refuse(e)
	return {"note": name}


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def search_items(doctype, txt, searchfield, start, page_len, filters):
	"""Items from the PIM for the page's product field - also the ones still switched off, which ERPNext's own search hides."""
	_owner_only()
	like = f"%{txt}%"
	return frappe.get_all("Item", filters={"lantav_id": ("is", "set")},
	                      or_filters={"name": ("like", like), "item_name": ("like", like), "lantav_id": ("like", like)},
	                      fields=["name", "item_name", "item_group"], order_by="item_name", limit_start=start,
	                      limit_page_length=page_len, as_list=True)
