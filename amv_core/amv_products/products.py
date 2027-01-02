"""AMV Products - everything the page can do. Only the owner (System Manager) may call it; the AI's user never may.

Products wait in the record type AMV Product; approving makes the ERPNext item (store.put_into_erpnext). `item` in the calls below is
the product's own ID. What a product IS (name, size, colour, code) is not changed here: "Suggest a correction" writes a line, the
product folder is corrected and the feed brings it back.
"""

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime, strip_html, today
from frappe.utils.xlsxutils import build_xlsx_response

from amv_core.amv_ai_approvals.ai_requests import ai_user
from amv_core.amv_products import configuration, missing, notes, rules, store
from amv_core.amv_products.questions import questions, remarks
from amv_core.amv_products.rules import (
	APPROVAL_OFF,
	APPROVAL_WAITING,
	CHANGE,
	CLEAN,
	CONFIRM,
	DECISIONS,
	ERROR,
	FITS,
	HSN_BY_HAND,
	HSN_CONFIRMED,
	HSN_STATUSES,
	PLACE,
	PRICE_LISTS,
	SOURCES,
	FeedError,
	browse,
	check_price,
	clean_hsn,
	clean_reason,
	current_price,
	decision,
	gst_check,
	line_state,
	plan_price,
	price_story,
	rates_today,
	reasons_to_look,
	run_state,
)
from amv_core.amv_products.store import PRODUCT

FIELDS = ("name", "item", "item_code", "item_name", "item_group", "brand", "lantav_id", "gst_hsn_code", "lantav_hsn_status",
          "lantav_supply_status", "lantav_price_status", "lantav_source_note", "lantav_approval", "change_waiting",
          "basic_rate", "basic_from", "mrp_rate", "mrp_from", "image", *PLACE)
SHOW = 200  # rows per table on the page
AT_ONCE = 50  # products per approve call; the page sends more in several calls


def _owner_only():
	frappe.only_for("System Manager")
	if frappe.session.user == ai_user():
		frappe.throw(_("Only the owner decides here, never the AI"), frappe.PermissionError)


def _refuse(error):
	frappe.throw(str(error), title=_("Products"))


def _rows(filters=None, more=()):
	"""Products as they count now: once an item exists its HSN and switch are read from ERPNext, not from the last proposal."""
	rows = frappe.get_all(PRODUCT, filters=filters or {}, fields=[*FIELDS, *more],
	                     order_by="item_group, lantav_product, lantav_variant, lantav_colour, item_name", limit_page_length=0)  # a product's lines together
	names = [r.item for r in rows if r.item]
	items = {}
	if names:
		items = {i.name: i for i in frappe.get_all("Item", filters={"name": ("in", names)}, limit_page_length=0,
		                                           fields=["name", "disabled", "gst_hsn_code", "lantav_hsn_status"])}
	for r in rows:
		if r.item in items:
			r.proposed_hsn = r.gst_hsn_code
			r.update({k: items[r.item][k] for k in ("disabled", "gst_hsn_code", "lantav_hsn_status")})
	return rows


def _add_prices(rows):
	"""Today's price before GST and MRP on each row."""
	prices = store.price_rows([r.item for r in rows if r.item])
	for r in rows:
		for kind in PRICE_LISTS:
			r[kind] = current_price(store.rows_of(r, kind, prices), today())
	return rows


def _template_rates(templates):
	"""{Item Tax Template: GST %}. India Compliance keeps the rate on the template; without it, the biggest line (IGST = the whole rate)."""
	if not templates:
		return {}
	if frappe.get_meta("Item Tax Template").has_field("gst_rate"):
		return {t.name: flt(t.gst_rate) for t in frappe.get_all("Item Tax Template", filters={"name": ("in", list(templates))},
		                                                         fields=["name", "gst_rate"], limit_page_length=0)}
	rates = {}
	for t in frappe.get_all("Item Tax Template Detail", filters={"parent": ("in", list(templates))}, fields=["parent", "tax_rate"],
	                        limit_page_length=0):
		rates[t.parent] = max(rates.get(t.parent, 0), flt(t.tax_rate))
	return rates


def _gst_rates(codes):
	"""{HSN: [GST % today]} from the tax rules on ERPNext's HSN records; [] = the HSN has none."""
	codes = sorted({c for c in codes if c})
	if not codes:
		return {}
	rules = frappe.get_all("Item Tax", filters={"parenttype": "GST HSN Code", "parent": ("in", codes)},
	                       fields=["parent", "item_tax_template", "valid_from"], limit_page_length=0)
	rate_of = _template_rates({r.item_tax_template for r in rules if r.item_tax_template})
	found = {c: [] for c in codes}
	for r in rules:
		if r.item_tax_template in rate_of:
			found[r.parent].append({"rate": rate_of[r.item_tax_template], "valid_from": r.valid_from})
	return {c: rates_today(rows, today()) for c, rows in found.items()}


def _waiting(names=None):
	"""Everything the owner has to decide, each with today's prices, its GST, what is open or wrong on it, and its group (rules.decision)."""
	filters = {"to_decide": 1}
	if names is not None:
		filters["name"] = ("in", names)
	rows = _add_prices(_rows(filters, more=("lantav_note",)))
	for r in rows:
		if r.item:  # what counts is what the item would get, not what it has
			r.gst_hsn_code, r.basic, r.mrp = r.proposed_hsn or r.gst_hsn_code, r.basic_rate or r.basic, r.mrp_rate or r.mrp
	rates = _gst_rates([r.gst_hsn_code for r in rows])
	for r in rows:
		r.gst = gst_check(rates.get(r.gst_hsn_code) or [], r.basic, r.mrp) if r.gst_hsn_code else None
		r.reasons = reasons_to_look(r, r.basic, r.mrp)
		if r.gst and r.gst["reason"]:
			r.reasons.append(r.gst["reason"])
		r.decision, r.remarks = decision(r.reasons, r.change_waiting), remarks(r)
	return rows


@frappe.whitelist()
def overview(item_group=None):
	_owner_only()
	waiting = _waiting()
	groups = {}
	for r in waiting:
		g = groups.setdefault(r.item_group, {"item_group": r.item_group, **dict.fromkeys(DECISIONS, 0)})
		g[r.decision] += 1
	shown = {d: [r for r in waiting if r.decision == d and (not item_group or r.item_group == item_group)] for d in DECISIONS}
	open_notes = frappe.get_all(notes.LOG, filters={"status": "Open"}, order_by="logged_on desc", limit_page_length=SHOW,
	                            fields=["name", "kind", "item", "lantav_id", "detail", "logged_on"])
	known = set(frappe.get_all(PRODUCT, filters={"name": ("in", [n.lantav_id for n in open_notes])}, pluck="name")) if open_notes else set()
	for n in open_notes:
		n.known = n.lantav_id in known
	return {
		"counts": {
			**{d: sum(g[d] for g in groups.values()) for d in DECISIONS},
			"approved": frappe.db.count("Item", {"lantav_id": ("is", "set"), "disabled": 0}),
		},
		"groups": sorted(groups.values(), key=lambda g: g["item_group"]),
		"lists": {d: {"rows": rows[:SHOW], "total": len(rows)} for d, rows in shown.items()},
		"open": open_notes, "open_total": frappe.db.count(notes.LOG, {"status": "Open"}),
		"run": _last_run(),
	}


@frappe.whitelist()
def names_to_approve(group, item_group=None):
	"""Every product of one group, of one type or of all, for "Approve all": the page shows only the first ones. approve() checks each again."""
	_owner_only()
	if group not in (CLEAN, CONFIRM, CHANGE):
		_refuse("Products with an error are not approved")
	rows = [r for r in _waiting() if r.decision == group and (not item_group or r.item_group == item_group)]
	types = {}
	for r in rows:
		types[r.item_group] = types.get(r.item_group, 0) + 1
	return {"names": [r.name for r in rows], "types": [{"item_group": g, "items": n} for g, n in sorted(types.items())]}


@frappe.whitelist()
def configuration_view(item_group=None, kind=None, status=None):
	"""What goes together, as the quotation page will use it: only for looking, it is corrected in the product folder and sent again."""
	_owner_only()
	rows = _rows(more=FITS)
	lines = [x for x in configuration.what_goes_together(rows) if not item_group or x["row"].item_group == item_group]
	counts = dict.fromkeys(configuration.KINDS, 0)
	for x in lines:
		counts[x["kind"]] += 1
	shown = [x for x in lines if (not kind or x["kind"] == kind) and (not status or x["status"] == status)]
	page, by_name = shown[:SHOW], {r.name: r for r in rows}
	linked = {i for x in page for c in x["choices"] for i in c["ids"]}
	return {"types": sorted({r.item_group for r in rows if any(r.get(k) for k in FITS)}), "counts": counts,
	        "look": sum(x["status"] == configuration.NOT_READY for x in lines), "statuses": [configuration.READY, configuration.NOT_READY],
	        "items": page, "total": len(shown),
	        "names": {i: {"name": i, "item": by_name[i].item, "title": by_name[i].item_name, "state": line_state(by_name[i])} for i in linked if i in by_name}}


@frappe.whitelist()
def sources_view(item_group=None, what=None):
	"""What the brand wrote about each product in its own papers, and in which paper: only for looking, it comes from the feed."""
	_owner_only()
	rows = [(r, missing.not_in(r)) for r in _rows({"item_group": item_group} if item_group else None, more=SOURCES)]
	shown = [(r, no) for r, no in rows if not what or what in no]
	return {"types": sorted(set(frappe.get_all(PRODUCT, pluck="item_group", limit_page_length=0))),
	        "counts": {name: sum(bool(r.get(f"{name}_name")) for r, _no in rows) for name in missing.NO_PAPER}, "none": sum(missing.NO_SOURCE in no for _r, no in rows),
	        "filters": [*missing.NO_PAPER.values(), missing.NO_SOURCE], "items": [{"row": r, "not_in": no} for r, no in shown[:SHOW]], "total": len(shown)}


def _open_rows(item_group=None, what=None):
	"""[(product, what is missing)], approved or waiting; a switched-off one is not asked for."""
	rows = [(r, missing.what_is_missing(r)) for r in _rows({"item_group": item_group} if item_group else None, more=(*FITS, *SOURCES)) if line_state(r) != "Off"]
	return [(r, m) for r, m in rows if m and (not what or what in m)]


@frappe.whitelist()
def missing_view(item_group=None, what=None):
	"""Every product with something still to be confirmed, and how often each thing is missing."""
	_owner_only()
	rows, shown = _open_rows(item_group), _open_rows(item_group, what)
	for r, _m in shown[:SHOW]:
		r.state, r.remarks = line_state(r), remarks(r)
	return {"types": sorted(set(frappe.get_all(PRODUCT, pluck="item_group", limit_page_length=0))),
	        "counts": {w: sum(w in m for _r, m in rows) for w in missing.WHAT}, "items": [{"row": r, "missing": m} for r, m in shown[:SHOW]], "total": len(shown)}


@frappe.whitelist()
def missing_sheet(item_group=None, what=None):
	"""The list as an Excel file, to ask the brand."""
	_owner_only()
	build_xlsx_response(missing.sheet([(r, questions(r)) for r, _m in _open_rows(item_group, what)]), "To be confirmed")


@frappe.whitelist()
def browse_view(path=None):
	"""The tree brand > division > category > type > product > variant, colour, code: one step of it, only for looking."""
	_owner_only()
	path = json.loads(path) if isinstance(path, str) and path else path or []
	if not isinstance(path, list) or not all(isinstance(p, str) for p in path):
		_refuse("This place in the tree cannot be read")
	try:
		entries = browse(_rows(), path)
	except FeedError as e:
		_refuse(e)
	for r in _add_prices([r for e in entries for r in e.get("rows", [])]):
		r.state = line_state(r)
	return {"path": path, "entries": entries}


@frappe.whitelist()
def hsn_view(hsn=None, status=None):
	"""Every HSN in use with its types and how sure it is; below it the products, of one HSN ("none" = without) and / or one status."""
	_owner_only()
	rows = _rows()
	codes, missing = {}, {}
	for r in rows:
		code = r.gst_hsn_code or ""
		c = codes.setdefault(code, {"hsn": code, "types": set(), "items": 0, **dict.fromkeys(HSN_STATUSES, 0)})
		c["types"].add(r.item_group)
		c["items"] += 1
		if code and r.lantav_hsn_status in HSN_STATUSES:
			c[r.lantav_hsn_status] += 1
		if not code:
			missing[r.item_group] = missing.get(r.item_group, 0) + 1
	wanted = "" if hsn == "none" else hsn
	shown = [r for r in rows if (not hsn or (r.gst_hsn_code or "") == wanted) and (not status or r.lantav_hsn_status == status)]
	return {"codes": [{**c, "types": sorted(c["types"])} for _hsn, c in sorted(codes.items())], "items": shown[:SHOW], "total": len(shown),
	        "missing": [{"item_group": g, "items": n} for g, n in sorted(missing.items())]}


@frappe.whitelist()
def prices_view(item_group=None):
	"""Price before GST and MRP of every product: today's with its date, the one before it and the next one coming."""
	_owner_only()
	rows = _rows({"item_group": item_group} if item_group else None)
	shown = rows[:SHOW]
	prices = store.price_rows([r.item for r in shown if r.item])
	for r in shown:
		for kind in PRICE_LISTS:
			r[kind] = price_story(store.rows_of(r, kind, prices), today())
	types = sorted(set(frappe.get_all(PRODUCT, pluck="item_group", limit_page_length=0)))
	return {"types": types, "items": shown, "total": len(rows)}


def _last_run():
	rows = frappe.get_all(notes.RUN, order_by="started_on desc", limit_page_length=1,
	                      fields=["name", "started_on", "last_line_on", "finished_on", "expected", *notes.COUNTERS])
	if not rows:
		return None
	return {**rows[0], "state": run_state(rows[0], now_datetime())}


@frappe.whitelist(methods=["POST"])
def approve(items, group=CLEAN):
	"""Make the ERPNext items, or bring a new price or HSN to them. Only products of the group the owner chose pass, and clean ones; an error never."""
	_owner_only()
	names = json.loads(items) if isinstance(items, str) else items
	if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names):
		_refuse("Choose at least one product")
	if len(names) > AT_ONCE:
		_refuse(f"At most {AT_ONCE} products in one call")
	if group not in (CLEAN, CONFIRM, CHANGE):
		_refuse("Products with an error are not approved")
	waiting = {r.name: r for r in _waiting(names)}
	done, refused = [], []
	for name in dict.fromkeys(names):
		row = waiting.get(name)
		if not row:
			refused.append({"item": name, "why": "not waiting any more"})
			continue
		if row.decision == ERROR or row.decision not in (CLEAN, group):
			refused.append({"item": name, "why": ", ".join([*row.reasons, *filter(None, [row.change_waiting])])})
			continue
		frappe.db.savepoint("amv_approve")
		try:
			doc = store.get(name)
			store.put_into_erpnext(doc)
			notes.note("Approved", "; ".join(filter(None, [row.change_waiting, ", ".join(row.reasons)])) or "Clean", doc.item, name)
			done.append(name)
		except (FeedError, frappe.ValidationError) as e:
			frappe.db.rollback(save_point="amv_approve")
			frappe.clear_messages()
			refused.append({"item": name, "why": strip_html(str(e)) or type(e).__name__})
	return {"approved": done, "refused": refused}


@frappe.whitelist(methods=["POST"])
def switch_off(item, reason):
	_owner_only()
	try:
		doc, reason = store.get(item), clean_reason(reason)
		if doc.lantav_approval == APPROVAL_OFF:
			raise FeedError(f"{doc.item_name} is switched off already")
	except FeedError as e:
		_refuse(e)
	if doc.item:
		store.change_item(doc.item, {"disabled": 1})
	doc.lantav_approval = APPROVAL_OFF
	store.settle(doc)
	notes.note("Switched off", reason, doc.item, doc.name)
	return {"item": doc.name}


@frappe.whitelist(methods=["POST"])
def wait_again(item, reason):
	"""A switched-off product goes back among those waiting; it is not switched on by this."""
	_owner_only()
	try:
		doc, reason = store.get(item), clean_reason(reason)
		if doc.lantav_approval != APPROVAL_OFF:
			raise FeedError(f"{doc.item_name} is not switched off")
	except FeedError as e:
		_refuse(e)
	doc.lantav_approval = APPROVAL_WAITING
	store.settle(doc)
	notes.note("Waiting again", reason, doc.item, doc.name)
	return {"item": doc.name}


def _known_hsn(hsn):
	hsn = clean_hsn(hsn)
	if not frappe.db.exists("GST HSN Code", hsn):
		raise FeedError(f"HSN {hsn} is not in ERPNext's list - check the digits")
	return hsn


def _write_hsn(doc, hsn, status, source):
	"""The owner's own decision: it counts at once, also on an item that exists."""
	doc.update({"gst_hsn_code": hsn, "lantav_hsn_status": status, "lantav_source_note": source})
	if doc.item:
		store.change_item(doc.item, {"gst_hsn_code": hsn, "lantav_hsn_status": status})
	store.settle(doc)


def _hsn_now(doc):
	return (frappe.db.get_value("Item", doc.item, "gst_hsn_code") if doc.item else doc.gst_hsn_code) or ""


@frappe.whitelist(methods=["POST"])
def set_hsn(hsn, reason, item=None, item_group=None):
	"""Type an HSN for one product, or for every product of a type that has none."""
	_owner_only()
	try:
		hsn, reason = _known_hsn(hsn), clean_reason(reason, "source of the HSN")
		if bool(item) == bool(item_group):
			raise FeedError("Choose one product or one type")
		if item:
			docs = [store.get(item)]
			if docs[0].lantav_hsn_status == HSN_CONFIRMED:
				raise FeedError("This HSN is confirmed with a bill - use Check with the bill")
		else:
			docs = [store.get(r.name) for r in _rows({"item_group": item_group}) if not r.gst_hsn_code]
			if not docs:
				raise FeedError(f"No product of {item_group} is without an HSN")
	except FeedError as e:
		_refuse(e)
	for doc in docs:
		before = _hsn_now(doc)
		_write_hsn(doc, hsn, HSN_BY_HAND, reason)
		notes.note("HSN set", f"{before or 'none'} -> {hsn} - {reason}", doc.item, doc.name)
	return {"result": "set", "items": len(docs)}


@frappe.whitelist(methods=["POST"])
def confirm_hsn(item, hsn, reason, replace=0):
	"""Compare with the brand's bill. Same (or none yet) = confirmed. Different = nothing changes until the owner says replace."""
	_owner_only()
	try:
		doc, hsn, reason = store.get(item), _known_hsn(hsn), clean_reason(reason, "number of the bill")
	except FeedError as e:
		_refuse(e)
	ours = _hsn_now(doc)
	if ours and hsn != ours and not cint(replace):
		return {"result": "different", "ours": ours, "bill": hsn}
	_write_hsn(doc, hsn, HSN_CONFIRMED, f"bill: {reason}")
	if not ours or hsn == ours:
		notes.note("HSN confirmed", f"{hsn} - bill: {reason}", doc.item, doc.name)
		return {"result": "confirmed", "ours": ours, "bill": hsn}
	notes.note("HSN replaced", f"{ours} -> {hsn} - bill: {reason}", doc.item, doc.name)
	return {"result": "replaced", "ours": ours, "bill": hsn}


def hsn_from_bill(item, hsn, bill_no):
	"""The owner approved a purchase bill (amv_buying): its HSN counts for the product. Nothing to do when it is confirmed with the same HSN."""
	name = frappe.db.get_value(PRODUCT, {"item": item}, "name")
	if not name:
		return None
	doc = store.get(name)
	if doc.lantav_hsn_status == HSN_CONFIRMED and _hsn_now(doc) == hsn:
		return None
	return confirm_hsn(name, hsn, bill_no, replace=1)


def piece_codes(items):
	"""{item: [{code, name}] of its packages} for the items that stand in AMV Products."""
	return {r.item: rules.pieces_in(r.lantav_piece_codes) for r in frappe.get_all(PRODUCT, filters={"item": ("in", list(items) or [""])}, fields=["item", "lantav_piece_codes"], limit_page_length=0)}


def parts_by_item(items):
	"""{item: [{code, name, qty}]} for the complete codes among them: the parts inside, by AMV Products."""
	of = {r.item: rules.parts_inside({"made_of": r.lantav_made_of}) for r in frappe.get_all(PRODUCT, filters={"item": ("in", list(items) or [""]), "lantav_made_of": ("is", "set")}, fields=["item", "lantav_made_of"], limit_page_length=0)}
	named = {r.name: r for r in frappe.get_all(PRODUCT, filters={"name": ("in", list({i for held in of.values() for i in held}) or [""])}, fields=["name", "item", "item_name"], limit_page_length=0)}
	return {item: [{"code": named[i].item or "", "name": named[i].item_name, "qty": q} for i, q in held.items() if i in named] for item, held in of.items()}


def pieces_from_bill(item, said, bill_no):
	"""The owner approved a purchase bill: the piece codes its annexure gives for this item are kept with the product."""
	name = frappe.db.get_value(PRODUCT, {"item": item}, "name")
	new = name and rules.newer_pieces(piece_codes([item])[item], said)
	if new:
		frappe.db.set_value(PRODUCT, name, "lantav_piece_codes", rules.pieces_text(new))
		notes.note("Piece codes", f"{', '.join(p['code'] for p in new)} - purchase bill {bill_no}", item, name)


@frappe.whitelist(methods=["POST"])
def add_price(item, kind, rate, valid_from, reason):
	"""The owner's own price: a new dated row in ERPNext, or on the waiting product. A date before the newest price is refused."""
	_owner_only()
	try:
		doc, reason = store.get(item), clean_reason(reason)
		price = check_price({"kind": kind, "rate": flt(rate), "valid_from": valid_from})
		rows = store.rows_of(doc, kind, store.price_rows([doc.item] if doc.item else []))
		plan = plan_price(rows, price)
		if plan == "same":
			raise FeedError(f"{price['price_list']} is {price['rate']:.2f} already")
		if plan != "add":
			newest = max(str(r["valid_from"] or "") for r in rows)
			raise FeedError(f"{price['price_list']}: choose a date after {newest}, the date of the present price")
	except FeedError as e:
		_refuse(e)
	if doc.item:
		store.add_item_price(doc.item, price)
	doc.update({f"{kind}_rate": price["rate"], f"{kind}_from": price["valid_from"]})
	if doc.lantav_price_status != "Price list":
		doc.lantav_price_status = "Provisional"
	store.settle(doc)
	notes.note("Price added", f"{price['price_list']} {price['rate']:.2f} from {price['valid_from']} - {reason}", doc.item, doc.name)
	return {"item": doc.name}


@frappe.whitelist(methods=["POST"])
def suggest_correction(item, text):
	_owner_only()
	try:
		doc, text = store.get(item), clean_reason(text, "correction")
	except FeedError as e:
		_refuse(e)
	return {"note": notes.note(notes.CORRECTION, text, doc.item, doc.name)}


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
	"""Products for the page's product field: found by name, code or our own ID."""
	_owner_only()
	like = f"%{txt}%"
	return frappe.get_all(PRODUCT, or_filters={"name": ("like", like), "item_name": ("like", like), "item_code": ("like", like)},
	                      fields=["name", "item_name", "item_code"], order_by="item_name", limit_start=start,
	                      limit_page_length=page_len, as_list=True)
