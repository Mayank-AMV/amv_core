"""What the pages New arrivals and Inventory and the form of a stock change show, and what their buttons do. The rules: stock_rules.py; the booking: changes.py."""

import json

import frappe
from frappe.utils import flt, today

from amv_core.amv_buying.bill import MONEY_ROLES
from amv_core.amv_products.rules import current_price
from amv_core.amv_products.store import price_rows
from amv_core.amv_stock import changes
from amv_core.amv_stock import stock_rules as rules


def _may_read():
	frappe.has_permission(changes.CHANGE, "read", throw=True)


def _may_act():
	return bool(frappe.has_permission(changes.CHANGE, "create") and (changes.by_ai() or frappe.has_permission(changes.CHANGE, "submit")))


def _sees_cost():
	return bool(MONEY_ROLES & set(frappe.get_roles()))


def _bought(items, company):
	"""The booked bills of these items, the oldest goods first."""
	heads = {h.name: h for h in frappe.get_all("Purchase Invoice", filters={"docstatus": 1, "update_stock": 1, "is_return": 0, "company": company},
	         fields=["name", "bill_no", "posting_date"], limit_page_length=0)}
	rows = frappe.get_all("Purchase Invoice Item", filters={"parenttype": "Purchase Invoice", "docstatus": 1, "item_code": ("in", list(items) or [""])},
	                      fields=["parent", "item_code", "qty", "base_net_amount", "cgst_amount", "sgst_amount", "igst_amount", "lantav_order_no", "warehouse"], limit_page_length=0)
	out = [{"item": r.item_code, "bill": h.bill_no or h.name, "since": str(h.posting_date), "order": r.lantav_order_no or "", "warehouse": r.warehouse,
	        "qty": flt(r.qty), "cost": flt(r.base_net_amount), "gst": flt(r.cgst_amount) + flt(r.sgst_amount) + flt(r.igst_amount)} for r in rows if (h := heads.get(r.parent))]
	return sorted(out, key=lambda x: (x["since"], x["bill"]))


def _still_here(bought, qty):
	"""The newest goods are the ones still in New arrivals: what came first left first."""
	out = []
	for b in reversed(bought):
		if qty <= 0:
			break
		out.insert(0, {"bill": b["bill"], "order": b["order"], "qty": min(qty, b["qty"])})
		qty -= b["qty"]
	return out


def _waiting(company):
	"""The AI's changes that wait for the owner: how many, and the pieces they take from New arrivals."""
	names = frappe.get_all(changes.CHANGE, filters={"docstatus": 0, "company": company, "status": rules.WAITING}, pluck="name", limit_page_length=0)
	taken = {}
	for name in names:
		for r in changes.approved_rows(company, name):
			if rules.use_of(r["from"]) == rules.NEW_ARRIVALS:
				for i, q in rules.pieces_of(r["made"]).items():
					taken[(i, r["from"])] = taken.get((i, r["from"]), 0) + q * r["pieces"]
	return len(names), taken


@frappe.whitelist()
def arrivals(prefer=None):
	"""The page New arrivals. prefer = {main part: [parts the person chose for it]}. Parts go together only when they lie at the same location."""
	_may_read()
	company, prefer = changes.company_of(), frappe.parse_json(prefer or "{}")
	at, rows = changes.places(company), []
	bins = changes.bins(company)
	arrived = {k: qty for k, (qty, _rate) in bins.items() if rules.use_of(k[1]) == rules.NEW_ARRIVALS and qty > 0}
	recs = changes.products_of(items=list({item for item, _place in arrived}), linked=True)
	waiting, taken = _waiting(company)
	bought = _bought({item for item, _place in arrived}, company)
	for place in dict.fromkeys(place for _item, place in arrived):
		here = {item: qty for (item, p), qty in arrived.items() if p == place}
		id_of = {r["item"]: i for i, r in recs.items() if r["item"] in here}
		lots = {id_of[item]: _still_here([b for b in bought if b["item"] == item and b["warehouse"] == at.get(place)], qty) for item, qty in here.items()}
		free = {id_of[item]: qty - taken.get((id_of[item], place), 0) for item, qty in here.items()}
		rows += [{**r, "at": place} for r in rules.suggest(free, recs, lots, prefer)]
	if _sees_cost():
		prices = price_rows([r["item"] for r in recs.values() if r["item"]])
		every = {r["item"]: i for i, r in recs.items() if r["item"]}
		there = {}
		for (item, _place), (qty, _rate) in bins.items():
			there[every.get(item)] = there.get(every.get(item), 0) + qty
		add_cost(rows, recs, {(every[item], p): rate for (item, p), (_q, rate) in bins.items() if item in every}, _in_force(prices, "basic", recs),
		         rules.gst_share([(every[b["item"]], b["qty"], b["cost"], b["gst"]) for b in bought if b["item"] in every], there))
	return {"rows": rows, "places": _ours(at), "for_sale": [p for p in _ours(at) if rules.use_of(p) in rules.FOR_SALE], "locations": _names(company), "waiting": waiting, "may_act": _may_act()}


def _in_force(prices, kind, recs):
	"""{id: the price of this kind that counts today}"""
	return {i: current_price(prices.get((r["item"], kind), []), today()) or 0 for i, r in recs.items()}


def add_cost(rows, recs, rates, cpl, gst):
	"""New arrivals for the owner and accounts: cost and GST of one piece of every part, and of the parts inside a complete code. rates = {(id, place): cost each};
	gst = {id: share of the cost}."""
	for r in rows:
		for p in r["parts"]:
			p["cost"] = rates.get((p["id"], r["at"])) or 0
			p["gst"] = p["cost"] * (gst.get(p["id"]) or 0)
			p.update(rules.inside(p["id"], recs, cpl, p["cost"], p["gst"]))


def _ours(at):
	"""The places goods are put in, without New arrivals."""
	return [p for p in at if rules.use_of(p) in rules.PLACES]


def _names(company):
	return [x["warehouse_name"] for x in changes.locations(company)]


@frappe.whitelist()
def inventory():
	"""The page Inventory. Cost and GST only for the owner and accounts."""
	_may_read()
	company, money = changes.company_of(), _sees_cost()
	stock = changes.bins(company)
	items = {item for item, _place in stock}
	sets, made_of = changes.sets_now(company)
	recs = changes.products_of(items=list(items), ids={i for m in made_of.values() for i in rules.pieces_of(m)}, linked=True)
	id_of = {r["item"]: i for i, r in recs.items() if r["item"]}
	codes = [*items, *(recs[i]["item"] for m in made_of.values() for i in rules.pieces_of(m))]
	bought, prices = _bought(codes, company), price_rows([r["item"] for r in recs.values() if r["item"]])
	there = {}
	for (item, _place), (q, _rate) in stock.items():
		there[id_of.get(item)] = there.get(id_of.get(item), 0) + q
	gst = rules.gst_share([(id_of[b["item"]], b["qty"], b["cost"], b["gst"]) for b in bought], there)
	lines, wrong = rules.inventory({(id_of[i], p): q for (i, p), (q, _r) in stock.items()}, {(id_of[i], p): r for (i, p), (_q, r) in stock.items()}, sets, made_of, recs,
	                               _in_force(prices, "mrp", recs), gst, _in_force(prices, "basic", recs))
	each = {(i, p): (rate, rate * gst.get(i, 0)) for (item, p), (_q, rate) in stock.items() if (i := id_of.get(item))}
	return page_of(lines, wrong, money, open_goods(arrivals()["rows"], each if money else {}), _may_act(),
	               sorted({p for (_i, p), (q, _r) in stock.items() if q > 0 and rules.use_of(p) not in rules.USES}), _ours(changes.places(company)), _names(company))


def page_of(lines, wrong, money, still_open, may_act, elsewhere=(), places=rules.PLACES, locations=()):
	"""What the page gets: without the right to see it, no cost leaves the server."""
	for line in lines:
		if not money:
			for part in (*line["parts"], *(h for p in line["parts"] for h in p.get("holds", ())), *line["places"].values()):
				part.pop("cost", None)
				part.pop("gst", None)
	return {"lines": lines, "wrong": wrong, "open": still_open, "elsewhere": list(elsewhere), "money": int(money), "may_act": int(may_act), "places": list(places), "locations": list(locations), "for_sale": [p for p in places if rules.use_of(p) in rules.FOR_SALE]}


def open_goods(rows, each):
	"""What still lies in New arrivals, for the line To do. each = {(id, place): (cost, GST)}, empty for a person who may not see it."""
	out = {"pieces": sum(r["pieces"] for r in rows), "missing": sum(1 for r in rows for p in r["parts"] if p.get("missing"))}
	if each:
		out.update({word: sum(each[(p["id"], r["at"])][n] * p["have"] for r in rows for p in r["parts"]) for n, word in enumerate(("cost", "gst"))})
	return out


# ---------- the buttons ----------

def _rows(rows):
	rows = frappe.parse_json(rows)
	if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
		frappe.throw("Nothing chosen.", title="Stock")
	return rows


@frappe.whitelist(methods=["POST"])
def place(rows):
	"""Goods from New arrivals to their location, as products or as single parts. rows = [{made, to, pieces, from}]; from = at which location they arrived."""
	return changes.record(rules.ARRIVAL, [{**r, "from": r.get("from") or rules.NEW_ARRIVALS} for r in _rows(rows)])


@frappe.whitelist()
def place_view(makes, free, at):
	"""The window Place of New arrivals for one line of that page: makes = [[product, how many are proposed]], free = {part: pieces that came}, at = where they lie."""
	_may_read()
	makes, free = frappe.parse_json(makes), {i: frappe.utils.cint(n) for i, n in frappe.parse_json(free).items()}
	company = changes.company_of()
	recs = changes.products_of(ids={*free, *(i for m, _n in makes for i in rules.pieces_of(m))}, linked=True)
	return rules.place_view(makes, free, recs, [p for p in _ours(changes.places(company)) if rules.location_of(p) == rules.location_of(at)])


@frappe.whitelist(methods=["POST"])
def move(rows):
	"""Products, sections or parts to another place, several at once. rows = [{made, pieces, from, to}]; to = "" for a product that is
	taken apart: the rows after it move its single parts, the others stay."""
	return changes.record(rules.MOVE, _rows(rows))


@frappe.whitelist()
def move_view(made):
	"""The window Move of Inventory for these products: how everything that belongs to them stands now, and what can be made of it. made = [product]."""
	_may_read()
	asked = frappe.parse_json(made)
	return rules.move_view(asked, *_stand(ids={i for m in asked for i in rules.pieces_of(m)}))


def _stand(ids=()):
	"""(pieces by product and place, products made from parts, what they are made of, the product records, our places)"""
	company = changes.company_of()
	places = _ours(changes.places(company))
	stock = {key: qty for key, (qty, _rate) in changes.bins(company).items() if key[1] in places}
	sets, made_of = changes.sets_now(company)
	recs = changes.products_of(items=list({item for item, _place in stock}), ids={*ids, *(i for m in made_of.values() for i in rules.pieces_of(m))}, linked=True)
	id_of = {r["item"]: i for i, r in recs.items() if r["item"]}
	return {(id_of[item], p): qty for (item, p), qty in stock.items() if item in id_of}, sets, made_of, recs, places


@frappe.whitelist(methods=["POST"])
def arrange(before, after):
	"""Button Move of that window: from how it stood to how it should be, as one change. before / after = [{made, at: {place: pieces}}]."""
	before, after = _rows(before), _rows(after)
	have, sets, made_of, _recs, places = _stand()
	try:
		rules.check_now(before, after, have, sets, made_of, places)
		rows = rules.arranging(before, after, places)
	except rules.StockError as e:
		frappe.throw(str(e), title="Stock")
	return changes.record(rules.MOVE, rows)


def _loose(made, source, everywhere):
	"""({(id, place): single pieces}, products): in this place, or in every place of its location."""
	company = changes.company_of()
	near = lambda p: p == source or (everywhere and rules.use_of(p) in rules.USES and rules.location_of(p) == rules.location_of(source))
	stock = {key: qty for key, (qty, _rate) in changes.bins(company).items() if near(key[1])}
	sets, made_of = changes.sets_now(company)
	recs = changes.products_of(items=list({item for item, _place in stock}), ids={i for m in (made, *made_of.values()) for i in rules.pieces_of(m)}, linked=True)
	id_of = {r["item"]: i for i, r in recs.items() if r["item"]}
	free = rules.unbound({(id_of[item], p): qty for (item, p), qty in stock.items() if item in id_of}, {k: n for k, n in sets.items() if near(k[1])}, made_of)
	return {k: n for k, n in free.items() if n > 0}, recs


def _chosen(made, ids, source, target=None):
	"""(as it is, as the person chose it, the single pieces by place). target = Make complete: the parts may come from every place of the location."""
	made = frappe.parse_json(made)
	free, recs = _loose(made, source, bool(target))
	return made, parts_page(made, frappe.parse_json(ids or "null"), free, recs, target), free


def parts_page(made, ids, free, recs, target=None):
	here = {}
	for (i, _place), n in free.items():
		here[i] = here.get(i, 0) + n
	page = rules.choose_parts(made, ids, here, recs)
	for s in page["slots"] if target else ():
		for o in s["options"]:
			o["at"] = [[p, int(n)] for (i, p), n in sorted(free.items()) if i == o["id"]]
	return page


@frappe.whitelist()
def parts_of(made, source, ids=None, target=None):
	"""The window Change, or Make complete (with target): what is chosen for this product and what else fits and is there."""
	_may_read()
	return _chosen(made, ids, source, target)[1]


@frappe.whitelist(methods=["POST"])
def change(made, ids, pieces, source):
	"""The product gets the chosen parts; what it no longer holds, or all of it when a compulsory part is missing, is a single part in the same place."""
	made, now, _free = _chosen(made, ids, source)
	return changes.record(rules.CHANGED, [{"made": made, "pieces": pieces, "from": source, "to": ""}, {"made": now["made"], "pieces": pieces, "from": "", "to": source}])


@frappe.whitelist(methods=["POST"])
def make(made, ids, pieces, source, target):
	"""Make complete: a main part with the chosen parts becomes one product, standing in target; its parts come from any place of the location."""
	_made, now, free = _chosen(made, ids, source, target)
	if now["missing"]:
		frappe.throw(f"Missing: {', '.join(now['missing'])}", title="Stock")
	return changes.record(rules.MADE, rules.making(now["made"], frappe.utils.cint(pieces), source, target, free))

@frappe.whitelist(methods=["POST"])
def take_off(made, pieces, source):
	"""A product whose parts were sold or moved in ERPNext itself leaves the list; no goods are moved."""
	return changes.record(rules.OFF, [{"made": frappe.parse_json(made), "pieces": pieces, "from": source, "to": ""}])


# ---------- Stock Approvals: one change ----------

@frappe.whitelist()
def change_view(name):
	"""A change as the owner approves it: one line per product, now and after."""
	doc = frappe.get_doc(changes.CHANGE, name)
	doc.check_permission("read")
	rows = changes.approved_rows(doc.company, name)
	recs = changes.products_of(ids={i for r in rows for i in rules.pieces_of(r["made"])}, linked=True)
	return {**change_lines(doc.kind, rows, recs), "status": doc.status, "sent_back": doc.sent_back, "draft": int(not doc.docstatus), "stock_entry": doc.stock_entry, "source_type": doc.source_type, "source_name": doc.source_name,
	        "may_decide": int(not doc.docstatus and doc.status == rules.WAITING and "System Manager" in frappe.get_roles() and not changes.by_ai()), "modified": str(doc.modified)}


def change_lines(kind, rows, recs):
	out = {}
	if kind == rules.CHANGED:  # one product: as it was, and as it is after
		old, new = (next(r for r in rows if r[side]) for side in ("from", "to"))
		now, before = (rules.pieces_of(r["made"]) for r in (new, old))
		said, line = rules.describe(new["made"], recs), change_lines("", [{**old, "to": old["from"]}], recs)["lines"][0]
		names = lambda more: [recs[i]["name"] for i in more.elements()]
		apart = rules.is_single(new["made"]) and rules.is_part(new["made"], recs)
		return {"kind": kind, "lines": [{**line, "after": "Single parts" if apart else said["name"], "after_colour": "" if apart else said["colour"], "added": names(now - before), "gone": [] if apart else names(before - now)}]}
	if kind == rules.MADE:  # one product: where its parts are now, and where it will stand
		new, used = next(r for r in rows if not r["from"]), [r for r in rows if r["from"]]
		line = change_lines("", [{**new, "from": new["to"]}], recs)["lines"][0]
		return {"kind": kind, "lines": [{**line, "now": [[recs[r["key"]]["name"], r["from"], r["pieces"]] for r in used]}]}
	for r in rows:  # a move may also put a product together: joined, from = ""
		said = rules.describe(r["made"], recs)
		line = out.setdefault((r["key"], r["from"]), {"name": said["name"], "colour": said["colour"], "sure": said["sure"], "set": int(not rules.is_single(r["made"])), "part": int(rules.is_part(r["made"], recs)), "pieces": 0, "apart": 0, "joined": int(not r["from"]), "from": r["from"], "to": [],
		                      "parts": [{"code": recs[i]["item"], "name": recs[i]["name"], "qty": q} for i, q in rules.pieces_of(r["made"]).items()]})
		line["pieces"] += r["pieces"]
		if kind == rules.MOVE and not r["to"]:
			line["apart"] += r["pieces"]
		else:
			line["to"].append([r["to"], r["pieces"]])
	return {"kind": kind, "lines": list(out.values()), **({"pieces": rules.pieces_changed(kind, rows)} if kind else {})}


def _waiting_change(name, modified):
	frappe.only_for("System Manager")
	if changes.by_ai():
		frappe.throw("Only the owner decides here, never the AI.", frappe.PermissionError)
	doc = frappe.get_doc(changes.CHANGE, name)
	if doc.docstatus or doc.status != rules.WAITING:
		frappe.throw(f"{doc.name} does not wait for approval any more.")
	if str(doc.modified) != str(modified):
		frappe.throw(f"{doc.name} was changed meanwhile. Reload it and look again.", title="Changed meanwhile")
	return doc


@frappe.whitelist(methods=["POST"])
def approve(name, modified):
	_waiting_change(name, modified).submit()


@frappe.whitelist(methods=["POST"])
def send_back(name, modified, reason):
	reason = (reason or "").strip()
	if not reason:
		frappe.throw("Write what should be corrected.")
	doc = _waiting_change(name, modified)
	doc.db_set({"status": rules.SENT_BACK, "sent_back": reason})
	doc.add_comment("Info", f"sent this change back: {frappe.utils.escape_html(reason)}")
