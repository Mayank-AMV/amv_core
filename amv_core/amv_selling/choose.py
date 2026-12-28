"""The window "Choose product" on ERPNext's own Quotation: find a product, what fits it, and the rows for the quotation.

The rules are in parts_rules.py, what fits what comes from AMV Products. The window only shows; every choice is checked here, and once more
when the quotation is saved (quotation.py), so a row typed by hand or sent by the AI follows the same rules."""

import json

import frappe
from frappe.utils import cint, flt, today

from amv_core.amv_products.rules import APPROVAL_APPROVED, current_price
from amv_core.amv_products.store import PRODUCT, price_rows
from amv_core.amv_selling import parts_rules as rules

FIELDS = ("name", "item", "item_name", "image", "lantav_product", "lantav_variant", "lantav_colour", "lantav_kind", "lantav_size",
          "lantav_needs", "lantav_goes_with", "lantav_optional", "lantav_accessory_for", "quote_name", "quote_words", "lantav_note")
FOUND = 20


def _rec(row):
	return {"id": row.name, "item": row.item, "name": row.item_name, "image": row.image, "product": row.lantav_product,
	        "variant": row.lantav_variant, "colour": row.lantav_colour, "kind": row.lantav_kind, "size": row.lantav_size,
	        "needs": row.lantav_needs, "goes_with": row.lantav_goes_with, "optional": row.lantav_optional,
	        "accessory_for": row.lantav_accessory_for, "quote_name": row.quote_name, "note": row.lantav_note,
	        "words": json.loads(row.quote_words) if row.quote_words else {}}


def _read(filters):
	return {r.name: _rec(r) for r in frappe.get_all(PRODUCT, filters=filters, fields=list(FIELDS), limit_page_length=0)}


def records_of(items):
	"""{item code: rec} for the items of a quotation; an item that did not come from the PIM is not in it."""
	return {r["item"]: r for r in _read({"item": ("in", list(items) or [""])}).values()}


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
		linked = {i for n in todo for key in ("needs", "goes_with", "optional") for choice in rules.split_links(recs[n][key]) for i in choice}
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


@frappe.whitelist()
def find(text):
	"""Products that can be started with: whole ones, main parts (a headboard, a body) and modular products as one entry."""
	_may_quote()
	words = str(text or "").split()
	if not words:
		return []
	filters = [["lantav_approval", "=", APPROVAL_APPROVED], ["item", "is", "set"], *(["item_name", "like", f"%{w}%"] for w in words[:6])]
	rows = frappe.get_all(PRODUCT, filters=filters, fields=list(FIELDS), order_by="item_name", limit_page_length=400)
	out, modular = [], set()
	for rec in map(_rec, rows):
		if rec["kind"] == rules.MODULAR and rules.is_part(rec):
			if not rules.is_loose(rec) and rec["product"] not in modular:
				modular.add(rec["product"])
				out.insert(0, {"id": rec["product"], "name": rec["product"], "modular": 1, "image": None})
		elif not rules.is_loose(rec) and not rules.is_blocked(rec):
			out.append({"id": rec["id"], "name": rec["name"], "modular": 0, "image": rec["image"]})
	return out[:FOUND]


@frappe.whitelist()
def options(name, modular=0):
	"""Everything the window needs for one product, in one answer: {start: [ids], recs: {id: {name, text, price, steps}}}."""
	_may_quote()
	if cint(modular):
		recs = _read({"lantav_product": name, "lantav_kind": rules.MODULAR})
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
	out = {}
	for i in on:
		rec = recs[i]
		steps = []
		for step in rules.steps(rec, extras):
			known = [recs[o] for o in step["options"] if o in recs]
			here = [o for o in known if o["id"] in on and not rules.is_blocked(o)]
			steps.append({"required": step["required"], "label": rules.label(known) if known else "", "missing": len(step["options"]) - len(here),
			              "options": [{"id": o["id"], "text": rules.option_text(o, known)} for o in here]})
		out[i] = {"name": rec["name"], "variant": rules.plain_variant(rec), "colour": rec["colour"], "steps": steps, "image": rec["image"],
		          "price": current_price(prices.get((rec["item"], "basic"), []), today()), "loose": rules.is_loose(rec)}
	return {"name": name, "modular": cint(modular), "recs": out,
	        "start": sorted((i for i in start if i in on and not rules.is_blocked(recs[i])), key=lambda i: recs[i]["name"])}


def _sections(sections):
	sections = json.loads(sections) if isinstance(sections, str) else sections
	if not isinstance(sections, list) or not sections:
		raise rules.NotPossible("Nothing chosen")
	return [([str(i) for i in s.get("ids") or []], max(flt(s.get("qty")) or 1, 0)) for s in sections]


@frappe.whitelist()
def build(sections, qty=1, modular=0, name=None):
	"""The rows for the quotation. sections = [{"ids": [main, part, ...], "qty": 1}]; a product that is not modular has one."""
	_may_quote()
	try:
		return _build(_sections(sections), flt(qty) or 1, cint(modular), (name or "").strip())
	except rules.NotPossible as e:
		frappe.throw(str(e), title="Choose product")


def _build(sections, qty, modular, own_name):
	recs = _read({"name": ("in", [i for ids, _q in sections for i in ids])})
	for ids, _q in sections:
		for i in ids:
			if i not in recs or not recs[i]["item"]:
				raise rules.NotPossible(f"{i} is not an approved product")
	extras = [r for r in recs.values() if rules.is_accessory(r)]
	recs = with_all_links(recs)  # so a refusal can name what is missing
	placed = [(rules.arrange(ids, recs, extras, alone=bool(modular)), q) for ids, q in sections]
	if modular:
		full, info, sure = rules.configuration(recs[placed[0][0][0][0]]["product"], placed, recs)
		if recs[placed[0][0][0][0]]["image"]:  # one photo stands for the whole range
			info.append("picture shows the range, colours and sections as listed")
	else:
		full, sure = rules.set_name(placed[0][0], recs)
		info = rules.set_info(placed[0][0], recs)
	picture = "" if modular else rules.set_picture(placed[0][0], recs)
	key, rows = frappe.generate_hash(length=8), []
	single = not modular and len(placed[0][0]) == 1
	for n, (section, section_qty) in enumerate(placed, 1):
		title, title_sure = rules.section_name(section, recs) if modular else ("", True)
		sure = sure and title_sure
		for i, role in section:
			row = {"item_code": recs[i]["item"], "qty": qty * (section_qty if modular else 1)}
			if not single:
				row.update({"lantav_set": key, "lantav_set_name": own_name or full, "lantav_set_info": "\n".join(info), "lantav_set_qty": qty,
				            "lantav_set_picture": picture,
				            "lantav_role": role, "lantav_part_name": recs[i]["words"].get("part") or "", "lantav_section": f"{key}-{n}" if modular else "", "lantav_section_name": title,
				            "lantav_section_qty": section_qty if modular else 0})
			rows.append(row)
	return {"name": own_name or full, "sure": sure or bool(own_name), "info": info, "rows": rows}
