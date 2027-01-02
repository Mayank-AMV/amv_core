"""One change of our stock (record type AMV Stock Change): goods to their location, a move, other parts for a product, a product made from single parts.

ERPNext does the counting: an approved change books ERPNext's own Stock Entry (Material Transfer). What is made from parts is not counted there, so it is
read out of the approved changes (stock_rules.sets_after). The AI only prepares a change; the owner's own is booked at once (Rule Book C5)."""

import json

import frappe
from frappe.utils import cint, flt, nowdate

from amv_core.amv_ai_approvals.ai_requests import ai_user
from amv_core.amv_buying.bill_fields import NEW_ARRIVALS
from amv_core.amv_products.store import PRODUCT
from amv_core.amv_selling import choose
from amv_core.amv_stock import stock_rules as rules

CHANGE, ROW = "AMV Stock Change", "AMV Stock Change Row"
PLACE_FIELDS = ("brand", "lantav_division", "lantav_category", "lantav_range", "item_group")
FIRST_LOCATION = {"warehouse_name": "Karnal 118/4", "city": "Karnal", "state": "Haryana"}
DELIVERIES = ("Delivery Note", "Sales Invoice")


def by_ai():
	return frappe.session.user == ai_user()


def company_of(asked=None):
	return asked or frappe.defaults.get_user_default("Company") or frappe.db.get_value("Company", {"is_group": 0}, "name")


def locations(company):
	"""[{name, warehouse_name, state, uses: {use: ERPNext's warehouse}}], the first one first. A location is a group warehouse of ERPNext; its uses are the
	warehouses in it, told by ERPNext's own field Warehouse Type. Of two with the same use the older one counts."""
	rows = frappe.get_all("Warehouse", filters={"company": company, "is_group": 0, "disabled": 0, "warehouse_type": ("in", rules.USES)}, fields=["name", "warehouse_type", "parent_warehouse"],
	                      order_by="creation asc", limit_page_length=0)
	out = {g.name: {**g, "uses": {}} for g in frappe.get_all("Warehouse", filters={"name": ("in", [r.parent_warehouse for r in rows] or [""])}, fields=["name", "warehouse_name", "state"], order_by="creation asc")}
	for r in rows:
		out[r.parent_warehouse]["uses"].setdefault(r.warehouse_type, r.name)
	return list(out.values())


def places(company):
	"""{our word: ERPNext's warehouse}. With one location a place is called by its use alone."""
	found = locations(company)
	return {(use if len(found) == 1 else f"{x['warehouse_name']}{rules.SEP}{use}"): x["uses"][use] for x in found for use in rules.USES if use in x["uses"]}


def ensure_places():
	"""The first location with its uses for every company that has none yet. The place New arrivals (amv_buying) moves into it with its goods;
	nothing else that exists is changed. A further location is added by hand: a group warehouse with its state, and in it one warehouse for each use."""
	made = []
	for use in rules.USES:
		if not frappe.db.exists("Warehouse Type", use):
			frappe.get_doc({"doctype": "Warehouse Type", "name": use}).insert(ignore_permissions=True)
	for company in frappe.get_all("Company", filters={"is_group": 0}, pluck="name"):
		top = frappe.db.get_value("Warehouse", {"company": company, "is_group": 1, "parent_warehouse": ("in", ("", None))}, "name")
		if not top or locations(company):
			continue
		at = frappe.get_doc({"doctype": "Warehouse", **FIRST_LOCATION, "company": company, "parent_warehouse": top, "is_group": 1}).insert(ignore_permissions=True).name
		for use in rules.USES:
			name = frappe.db.get_value("Warehouse", {"warehouse_name": use, "company": company, "is_group": 0}, "name")
			doc = frappe.get_doc("Warehouse", name) if name else frappe.get_doc({"doctype": "Warehouse", "warehouse_name": use, "company": company})
			doc.update({"parent_warehouse": at, "warehouse_type": use})
			doc.save(ignore_permissions=True)
		made.append(f"{company}: location {at} made, with {', '.join(rules.USES)}")
	return made


# ---------- products ----------

def _with_place(recs):
	rows = frappe.get_all(PRODUCT, filters={"name": ("in", list(recs) or [""])}, fields=["name", *PLACE_FIELDS], limit_page_length=0)
	for r in rows:
		recs[r.name].update({"brand": r.brand, "division": r.lantav_division, "category": r.lantav_category, "brand_range": r.lantav_range, "type": r.item_group})
	return recs


def _owners(ids):
	"""The products that name one of these parts in their links."""
	if not ids:
		return {}
	ids, links = set(ids), ("lantav_needs", "lantav_goes_with", "lantav_optional")
	rows = frappe.get_all(PRODUCT, or_filters=[[k, "is", "set"] for k in links], fields=["name", *links], limit_page_length=0)
	return choose.records_by_id([r.name for r in rows if any(ids & set(rules.parts.linked_ids(r[k])) for k in links)])


def products_of(items=(), ids=(), linked=False):
	"""{id: product}. An item that did not come through AMV Products stands for itself. linked = with everything that fits these."""
	recs = {r["id"]: r for r in choose.records_of(items).values()} if items else {}
	recs.update(choose.records_by_id(ids))
	known = {r["item"] for r in recs.values()} | set(recs)
	rest = [i for i in (*items, *ids) if i not in known]
	for r in frappe.get_all("Item", filters={"name": ("in", rest or [""])}, fields=["name", "item_name", "brand", "item_group", "image"], limit_page_length=0):
		recs[r.name] = {"id": r.name, "item": r.name, "name": r.item_name, "image": r.image, "product": r.item_name, "variant": "", "colour": "", "kind": "", "size": "", "needs": "",
		                "goes_with": "", "optional": "", "accessory_for": "", "quote_name": "", "note": "", "words": {}, "brand": r.brand, "type": r.item_group}
	if linked:
		mine = list(recs.values())
		recs = choose.with_all_links({**_owners([r["id"] for r in mine if rules.parts.is_part(r)]), **recs})
		named = {i for r in mine for options in rules.parts.split_links(r["accessory_for"]) for i in options}
		recs = {**choose.records_by_id((named | {i for r in mine for i in rules.parts_inside(r)}) - set(recs)), **recs}
	return _with_place(recs)


# ---------- what is booked ----------

def approved_rows(company, parent=None):
	"""The rows of the approved changes; the places in our words."""
	word = {v: k for k, v in places(company).items()}
	parents = [parent] if parent else frappe.get_all(CHANGE, filters={"docstatus": 1, "company": company}, pluck="name", limit_page_length=0)
	rows = frappe.get_all(ROW, filters={"parent": ("in", parents or [""]), "parenttype": CHANGE}, fields=["line_key", "made", "pieces", "from_place", "to_place"], order_by="parent asc, idx asc", limit_page_length=0)
	return [{"key": r.line_key, "made": json.loads(r.made), "pieces": r.pieces, "from": word.get(r.from_place, ""), "to": word.get(r.to_place, "")} for r in rows]


def sets_now(company):
	"""({(key, place): pieces}, {key: made})"""
	rows = [r for r in approved_rows(company) if r["key"].startswith(rules.SET)]
	return rules.sets_after(rows), {r["key"]: r["made"] for r in rows}


def bins(company):
	"""ERPNext's own count and average cost: {(item, place in our words): (pieces, cost each)}; another warehouse keeps its own name."""
	word = {v: k for k, v in places(company).items()}
	every = frappe.get_all("Warehouse", filters={"company": company, "is_group": 0}, pluck="name", limit_page_length=0)
	rows = frappe.get_all("Bin", filters={"warehouse": ("in", every or [""]), "actual_qty": ("!=", 0)}, fields=["item_code", "warehouse", "actual_qty", "valuation_rate"], limit_page_length=0)
	return {(r.item_code, word.get(r.warehouse, r.warehouse)): (flt(r.actual_qty), flt(r.valuation_rate)) for r in rows}


# ---------- the record (doctype/amv_stock_change) ----------

def prepare(doc):
	"""validate: names, keys and the status are worked out here, whatever was sent; what cannot be done is not saved."""
	doc.company = company_of(doc.company)
	doc.change_date = doc.change_date or nowdate()
	_set_status(doc)
	asked = []
	for row in doc.rows:
		try:
			asked.append(json.loads(row.made or "null"))
		except ValueError:
			asked.append(None)
	ids = {i for m in asked if isinstance(m, dict) for s in m.get("sections") or [] if isinstance(s, list) for i in s if isinstance(i, str)}
	recs = products_of(ids=ids, linked=True)
	for row, value in zip(doc.rows, asked, strict=True):
		try:
			made = rules.read_made(value, recs)
		except rules.StockError as e:
			frappe.throw(f"Row {row.idx}: {e}", title="Stock")
		said = rules.describe(made, recs)
		row.update({"made": json.dumps(made, sort_keys=True), "line_key": rules.key_of(made), "product_name": said["name"][:140], "colour": said["colour"][:140]})
	pieces = rules.pieces_changed(doc.kind, [{"made": json.loads(r.made), "pieces": cint(r.pieces), "from": r.from_place, "to": r.to_place} for r in doc.rows])
	doc.title = f"{doc.kind} · {pieces} pieces"
	if doc.docstatus < 2:
		check(doc, recs)


def _set_status(doc):
	before = None if doc.is_new() else frappe.db.get_value(CHANGE, doc.name, ["status", "sent_back"], as_dict=True)
	if by_ai():
		doc.status, doc.sent_back = rules.WAITING, ""
	else:
		doc.status, doc.sent_back = (before.status, before.sent_back) if before else ("", "")


def check(doc, recs):
	word = {v: k for k, v in places(doc.company).items()}
	rows = [{"key": r.line_key, "made": json.loads(r.made), "pieces": flt(r.pieces), "from": word.get(r.from_place, r.from_place or ""), "to": word.get(r.to_place, r.to_place or "")} for r in doc.rows]
	if not rows:
		frappe.throw("Nothing chosen.", title="Stock")
	sets, made_of = sets_now(doc.company)
	id_of = {r["item"]: i for i, r in recs.items() if r["item"]}
	have = {(id_of[item], place): qty for (item, place), (qty, _rate) in bins(doc.company).items() if item in id_of}
	names = {**{i: r["name"] for i, r in recs.items()}, **{r.line_key: r.product_name for r in doc.rows}}
	problems = rules.change_problems(doc.kind, rows, have, sets, {**made_of, **{r["key"]: r["made"] for r in rows}}, names, {x["warehouse_name"]: x["state"] for x in locations(doc.company)}, recs)
	if problems:
		frappe.throw("<ul>" + "".join(f"<li>{frappe.utils.escape_html(p)}</li>" for p in problems) + "</ul>", title="Stock")


def check_submit(doc):
	keep_from_ai(doc)
	if doc.kind == rules.SOLD and not doc.flags.by_delivery:
		frappe.throw("Products leave by a delivery in ERPNext, not by hand.", title="Stock")
	if doc.status in (rules.WAITING, rules.SENT_BACK):
		frappe.only_for("System Manager")
		if doc.status == rules.SENT_BACK:
			frappe.throw("This change was sent back. It can be approved once it is corrected.", title="Sent back")
	doc.status = rules.APPROVED


def keep_from_ai(doc):
	if by_ai():
		frappe.throw(f"{doc.name}: the AI may not submit, cancel or delete stock changes.", title="Not allowed")


def book(doc):
	"""on_submit: ERPNext's own Stock Entry, one line per code. What is only taken off the list moves nothing."""
	if doc.kind in rules.NO_GOODS_MOVE:
		return
	moved = {}
	recs = products_of(ids={i for r in doc.rows for i in rules.pieces_of(json.loads(r.made))})
	for row in doc.rows:
		if not row.from_place or not row.to_place or row.from_place == row.to_place:
			continue  # Make complete: the product itself, and a part that lies there already; Move: a product taken apart, its parts have rows of their own
		for i, each in rules.pieces_of(json.loads(row.made)).items():
			key = (recs[i]["item"], row.from_place, row.to_place)
			moved[key] = moved.get(key, 0) + each * row.pieces
	if not moved:
		return
	entry = frappe.new_doc("Stock Entry")
	entry.update({"stock_entry_type": "Material Transfer", "purpose": "Material Transfer", "company": doc.company, "remarks": f"{doc.name}: {doc.title}"})
	for (item, source, target), qty in moved.items():
		unit = frappe.db.get_value("Item", item, "stock_uom")
		entry.append("items", {"item_code": item, "s_warehouse": source, "t_warehouse": target, "qty": qty, "uom": unit, "stock_uom": unit, "conversion_factor": 1})
	entry.flags.ignore_permissions = True  # the right to submit this change decides
	entry.insert()
	entry.submit()
	doc.db_set("stock_entry", entry.name)


def check_cancel(doc):
	keep_from_ai(doc)
	if doc.kind == rules.SOLD and not doc.flags.by_delivery and frappe.db.get_value(doc.source_type, doc.source_name, "docstatus") == 1:
		frappe.throw(f"{doc.source_type} {doc.source_name} took these products along. Cancel that one.", title="Stock")


def take_back(doc):
	"""on_cancel: refused when a later change builds on it; then the later one is undone first."""
	left = rules.sets_after(approved_rows(doc.company))  # without this one: it is cancelled already
	if any(n < 0 for n in left.values()):
		frappe.throw("A later change of the same product builds on this one.", title="Not possible")
	if doc.stock_entry and frappe.db.get_value("Stock Entry", doc.stock_entry, "docstatus") == 1:
		entry = frappe.get_doc("Stock Entry", doc.stock_entry)
		entry.flags.ignore_permissions = True
		entry.flags.ignore_links = True
		entry.cancel()


def keep_entry(doc, method=None):
	"""before_cancel of ERPNext's Stock Entry: one that a change of ours made is taken back there, else the two would differ."""
	change = frappe.db.get_value(CHANGE, {"stock_entry": doc.name, "docstatus": 1}, "name")
	if change:
		frappe.throw(f"This entry belongs to {change}. Cancel that one.", title="Stock")


# ---------- deliveries (hooks.py doc_events, Delivery Note and Sales Invoice) ----------

def delivered(doc, method=None):
	"""on_submit: ERPNext has taken the codes out of stock; the products made from them leave Inventory with them."""
	if doc.get("is_return"):
		return  # goods that come back are parts again
	sets, made_of = sets_now(doc.company)
	if not sets:
		return
	at = places(doc.company)
	word = {v: k for k, v in at.items()}
	recs = products_of(ids={i for m in made_of.values() for i in rules.pieces_of(m)})
	id_of, gone = {r["item"]: i for i, r in recs.items() if r["item"]}, {}
	for r in frappe.get_all("Stock Ledger Entry", filters={"voucher_type": doc.doctype, "voucher_no": doc.name, "is_cancelled": 0, "actual_qty": ("<", 0)}, fields=["item_code", "warehouse", "actual_qty"], limit_page_length=0):
		if r.item_code in id_of and r.warehouse in word:
			key = (id_of[r.item_code], word[r.warehouse])
			gone[key] = gone.get(key, 0) - flt(r.actual_qty)
	took = rules.sold(gone, sets, made_of, recs)
	if took:
		change = frappe.get_doc({"doctype": CHANGE, "kind": rules.SOLD, "company": doc.company, "source_type": doc.doctype, "source_name": doc.name,
		                         "rows": [{"made": json.dumps(made_of[key]), "pieces": n, "from_place": at[place]} for key, place, n in took]})
		change.flags.update({"ignore_permissions": True, "by_delivery": True})  # the right to submit the delivery decides
		change.insert()
		change.submit()


def delivery_cancelled(doc, method=None):
	"""on_cancel: the goods are back, and so are the products."""
	for name in frappe.get_all(CHANGE, filters={"docstatus": 1, "source_type": doc.doctype, "source_name": doc.name}, pluck="name"):
		change = frappe.get_doc(CHANGE, name)
		change.flags.update({"ignore_permissions": True, "by_delivery": True})
		change.cancel()


# ---------- made by the pages and by the AI ----------

def record(kind, rows, company=None):
	"""rows = [{made, pieces, from, to}], the places in our words. The owner's own change is booked at once, the AI's waits."""
	company = company_of(company)
	at = places(company)
	doc = frappe.get_doc({"doctype": CHANGE, "kind": kind, "company": company, "rows": [
		{"made": json.dumps(r.get("made")), "pieces": cint(r.get("pieces")), "from_place": at.get(r.get("from")), "to_place": at.get(r.get("to"))} for r in rows]})
	doc.insert()
	if not by_ai():
		doc.submit()
	return {"name": doc.name, "waits": int(by_ai())}
