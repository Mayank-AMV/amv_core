"""The steps "Add a product" on the quotation page: find a product, what fits it, and the rows for the quotation.

The rules are in parts_rules.py, what fits what comes from AMV Products. The page only shows; every choice is checked here, and once more
when the quotation is saved (quotation.py), so a row typed by hand or sent by the AI follows the same rules."""

import json

import frappe
from frappe.utils import cint, flt, today

from amv_core.amv_products.rules import APPROVAL_APPROVED, current_price
from amv_core.amv_products.store import PRODUCT, price_rows
from amv_core.amv_selling import parts_rules as rules
from amv_core.amv_selling.product_lists import narrow

FIELDS = ("name", "item", "item_name", "image", "lantav_product", "lantav_variant", "lantav_colour", "lantav_kind", "lantav_range", "lantav_size",
          "lantav_needs", "lantav_goes_with", "lantav_optional", "lantav_accessory_for", "quote_name", "quote_words", "lantav_note", "lantav_made_of", "lantav_piece_codes")
PLACE = ("brand", "lantav_division", "lantav_category", "item_group")
FOUND = 20


def _rec(row):
	return {"id": row.name, "item": row.item, "name": row.item_name, "image": row.image, "product": row.lantav_product, "brand_range": row.lantav_range,
	        "variant": row.lantav_variant, "colour": row.lantav_colour, "kind": row.lantav_kind, "size": row.lantav_size,
	        "needs": row.lantav_needs, "goes_with": row.lantav_goes_with, "optional": row.lantav_optional,
	        "accessory_for": row.lantav_accessory_for, "quote_name": row.quote_name, "note": row.lantav_note, "made_of": row.lantav_made_of, "piece_codes": row.lantav_piece_codes,
	        "words": json.loads(row.quote_words) if row.quote_words else {}}


def _read(filters):
	return {r.name: _rec(r) for r in frappe.get_all(PRODUCT, filters=filters, fields=list(FIELDS), limit_page_length=0)}


def records_of(items):
	"""{item code: rec} for the items of a quotation; an item that did not come from the PIM is not in it."""
	return {r["item"]: r for r in _read({"item": ("in", list(items) or [""])}).values()}


def records_by_id(ids):
	return _read({"name": ("in", list(ids) or [""])})


def accessories_of(product_names):
	"""The products that may name one of these as "Accessory for"."""
	out = {}
	for name in product_names:
		out.update(_read({"lantav_accessory_for": ("like", f"%{name}%")}))
	return list(out.values())


def with_all_links(recs):
	"""These products and everything their links lead to."""
	todo = set(recs)
	while todo:
		linked = {i for n in todo for key in ("needs", "goes_with", "optional") for i in rules.linked_ids(recs[n][key])}
		new = _read({"name": ("in", list(linked - set(recs)) or [""])})
		recs.update(new)
		todo = set(new)
	return recs


def _on_sale(recs):
	"""The IDs that have a switched-on ERPNext item, so they can stand on a quotation."""
	items = [r["item"] for r in recs.values() if r["item"]]
	on = set(frappe.get_all("Item", filters={"name": ("in", items or [""]), "disabled": 0}, pluck="name", limit_page_length=0))
	return {i for i, r in recs.items() if r["item"] in on}


def _may_quote():
	frappe.has_permission("Quotation", "create", throw=True)


def _startable(filters):
	"""Approved products that can be started with: whole ones, main parts (a headboard, a body) and modular products as one entry."""
	filters = [["lantav_approval", "=", APPROVAL_APPROVED], ["item", "is", "set"], *filters]
	out, modular = [], set()
	for row in frappe.get_all(PRODUCT, filters=filters, fields=[*FIELDS, *PLACE], order_by="item_name", limit_page_length=0):
		rec = _rec(row)
		if rules.is_loose(rec):
			continue
		place = {"brand": row.brand or "", "division": row.lantav_division or "", "category": row.lantav_category or "",
		         "range": row.lantav_range or "", "product": row.lantav_product or "", "group": row.item_group or ""}
		if rec["kind"] == rules.MODULAR and rules.is_part(rec):
			key = (place["brand"], place["division"], place["category"], place["product"])
			if key not in modular:
				modular.add(key)
				out.insert(0, {**place, "id": rec["product"], "name": rec["product"], "modular": 1, "variant": "", "colour": "", "code": ""})
		else:
			out.append({**place, "id": rec["id"], "name": rec["name"], "modular": 0, "variant": rules.plain_variant(rec), "colour": rec["colour"] or "",
			            "code": rec["item"]})
	return out


@frappe.whitelist()
def lists(brand="", division="", category="", range="", product="", last=""):
	"""The lists of the window for what is chosen so far, and the sizes and colours once the product is known."""
	_may_quote()
	rows = _startable([])
	out = narrow(rows, {"brand": brand, "division": division, "category": category, "range": range, "product": product}, last)
	place = {k: out["at"][k] for k in ("brand", "division", "category", "range")}
	groups = {r["product"]: r["group"] for r in rows if all(r[k] == v for k, v in place.items() if v)}
	return {**out, "groups": {p: groups.get(p, "") for p in out["lists"]["product"]}}


@frappe.whitelist()
def find(text):
	"""Products by name or by code (Godrej's or ours); for a part that is not sold alone, the products it belongs to."""
	_may_quote()
	words = str(text or "").split()[:6]
	if not words:
		return []
	by_name = [["item_name", "like", f"%{w}%"] for w in words]
	searches = [by_name]
	if len(words) == 1 and len(words[0]) >= 5:
		searches = [[["item", "like", f"%{words[0]}%"]], [["name", "like", f"%{words[0]}%"]], by_name]
	out = []
	for search in searches:
		out = _startable(search)
		if out:
			break
	return (out or next(filter(None, map(_belongs_to, searches)), []))[:FOUND]


def _belongs_to(search):
	"""The products that take one of the found loose parts, each with the name of that part."""
	filters = [["lantav_approval", "=", APPROVAL_APPROVED], ["item", "is", "set"], *search]
	parts = [r for r in map(_rec, frappe.get_all(PRODUCT, filters=filters, fields=list(FIELDS), order_by="item_name", limit_page_length=50)) if rules.is_loose(r)]
	out, seen = [], set()
	for part in parts[:10]:
		if part["kind"] == rules.MODULAR:
			owners = [e for e in _startable([["lantav_product", "=", part["product"]]]) if e["modular"]]
		else:
			owners = [e for key in ("lantav_needs", "lantav_goes_with", "lantav_optional") for e in _startable([[key, "like", f"%{part['id']}%"]])
			          if not e["modular"]]
		for owner in owners:
			if owner["id"] not in seen:
				seen.add(owner["id"])
				out.append({**owner, "part": part["name"]})
	return out

def _step(step, recs, on):
	"""One choice for the window. An option that brings another part with it is offered only when such a part can be sold too. same = the part in the colour
	of the option that brings it: the window takes it by itself as long as "Same colour" is ticked."""
	known = [recs[o] for o in step["options"] if o in recs]
	here = [o for o in known if o["id"] in on and all(on & set(s["options"]) for s in rules.brought(step, o["id"]))]
	return {"required": step["required"], "same": step["usual"] if step.get("usual") in on else "", "label": rules.label(known) if known else "", "missing": len(step["options"]) - len(here),
	        "options": [{"id": o["id"], "text": rules.option_text(o, known, [recs[i] for i in step["brings"].get(o["id"], ())]), "brings": [_step(s, recs, on) for s in rules.brought(step, o["id"])]} for o in here]}


@frappe.whitelist()
def options(name, modular=0):
	"""Everything the window needs for one product, in one answer: {start: [ids], recs: {id: {name, text, price, steps}}}."""
	_may_quote()
	if cint(modular):
		recs = _read({"lantav_product": name, "lantav_kind": rules.MODULAR})
		range_ = next((r["brand_range"] for r in recs.values() if r["brand_range"]), "")
		if range_:  # the other modular products of its range, to join it
			own = {rules.system_of(r) for r in recs.values()}
			recs = {**recs, **{i: r for i, r in _read({"lantav_range": range_, "lantav_kind": rules.MODULAR}).items() if rules.system_of(r) in own}}
		start = [i for i, r in recs.items() if not rules.is_loose(r)]
	else:
		recs = _read({"name": name})
		start = [name] if name in recs else []
	if not start:
		frappe.throw(f"{name} is not in AMV Products")
	recs = with_all_links(recs)
	extras = accessories_of(start)
	recs.update({a["id"]: a for a in extras})
	on = _on_sale(recs)
	prices = price_rows([recs[i]["item"] for i in on])
	out, labels = {}, rules.section_labels(recs) if cint(modular) else {}
	for i in on:
		rec = recs[i]
		steps = [_step(step, recs, on) for step in rules.steps(rec, extras)]
		out[i] = {"name": rec["name"], "variant": rules.plain_variant(rec), "colour": rec["colour"], "steps": steps, "image": rec["image"],
		          "price": current_price(prices.get((rec["item"], "basic"), []), today()), "loose": rules.is_loose(rec),
		          "product": rec["product"], "joins": rec["words"].get("joins", ""), "group": labels.get(i, ("", ""))[0], "label": labels.get(i, ("", ""))[1]}
	return {"name": name, "modular": cint(modular), "recs": out,
	        "start": sorted((i for i in start if i in on), key=lambda i: recs[i]["name"])}


def _sections(sections):
	sections = json.loads(sections) if isinstance(sections, str) else sections
	if not isinstance(sections, list) or not sections:
		raise rules.NotPossible("Nothing chosen")
	return [([str(i) for i in s.get("ids") or []], max(flt(s.get("qty")) or 1, 0)) for s in sections]


@frappe.whitelist()
def build(sections, qty=1, modular=0, name=None, side=None):
	"""The rows for the quotation. sections = [{"ids": [main, part, ...], "qty": 1}]; a product that is not modular has one. side = left or right, asked
	when the answer names something under "side"."""
	_may_quote()
	try:
		return put_together(sections, flt(qty) or 1, cint(modular), (name or "").strip(), side if side in ("left", "right") else "")
	except rules.NotPossible as e:
		frappe.throw(str(e), title="Add a product")


def put_together(sections, qty, modular, own_name="", side=""):
	"""build for other code: says what is wrong with NotPossible."""
	sections = _sections(sections)
	recs = _read({"name": ("in", [i for ids, _q in sections for i in ids])})
	for ids, _q in sections:
		for i in ids:
			if i not in recs or not recs[i]["item"]:
				raise rules.NotPossible(f"{i} is not an approved product")
	extras = [r for r in recs.values() if rules.is_accessory(r)]
	recs = with_all_links(recs)  # so a refusal can name what is missing
	placed = [(rules.arrange(ids, recs, extras, alone=bool(modular)), q) for ids, q in sections]
	what_side = rules.side_of(placed, recs) if modular else ""
	if modular:
		placed = rules.in_row_order(placed, recs, side)
		rules.one_system(recs[ids[0]] for ids, _q in sections)
		full, info, sure = rules.configuration(rules.called(recs[placed[0][0][0][0]]), placed, recs, side)
	else:
		full, sure = rules.set_name(placed[0][0], recs)
		info = rules.set_info(placed[0][0], recs)
	picture = "" if modular else rules.set_picture(placed[0][0], recs)
	alone = bool(modular and rules.single_name(placed, recs))  # one product: no rows for sections
	reference = not picture and bool(modular or any(rules.only_reference(recs[i]) for i, role in placed[0][0] if role != rules.CHOSEN))  # one photo stands for a whole range; the photo of just this combination is exact
	key, rows = frappe.generate_hash(length=8), []
	single = not modular and len(placed[0][0]) == 1
	for n, (section, section_qty) in enumerate(placed, 1):
		title, title_sure = rules.section_name(section, recs) if modular and not alone else ("", True)
		colour = rules.own_colour(section, recs, info[0] if info else "") if title and len(placed) > 1 else ""
		title += f" ({colour})" if colour else ""
		sure = sure and title_sure
		for i, role in section:
			row = {"item_code": recs[i]["item"], "qty": qty * (section_qty if modular else 1)}
			if not single:
				row.update({"lantav_set": key, "lantav_set_name": own_name or full, "lantav_set_info": "\n".join(info), "lantav_set_qty": qty,
				            "lantav_set_picture": picture, "lantav_set_reference": int(reference),
				            "lantav_role": role, "lantav_part_name": rules.part_name(recs[i], section, recs, info[0] if modular and info else "", bool(title)), "lantav_section": f"{key}-{n}" if modular else "", "lantav_section_name": title,
				            "lantav_section_qty": section_qty if modular else 0})
			rows.append(row)
	return {"name": own_name or full, "sure": sure or bool(own_name), "info": info, "rows": rows, "side": what_side}
