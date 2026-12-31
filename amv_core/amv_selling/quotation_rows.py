"""The rows of a quotation as they are printed: products put together on the quotation page stand as one, each with one number.

arrange_rows works without a database; amv_quotation_products and amv_quotation_totals (named in hooks.py for print formats) read what they need.
A product the brand has to confirm first stands on the customer's paper without its price, also not in the total; our own papers (ours=True) show it."""

import re

import frappe
from frappe.utils import flt, rounded

from amv_core.amv_selling.parts_rules import is_blocked, only_reference, size_words, without_colour

ACCESSORY = "Accessory"
GST = ("cgst", "sgst", "igst")


def _taken_off(row):
	"""The discount given on this row itself."""
	return max(row.get("discount_amount") or 0, 0) * (row.get("qty") or 0)


def _gst_on(value, row):
	return sum(round(value * (row.get(f"{t}_rate") or 0) / 100, 2) for t in GST)


def _gst(row):
	"""GST on the row's own price. ERPNext has it after its share of a discount on the whole quotation, which we print as one line at the end."""
	charged = sum((row.get(f"{t}_amount") or 0) for t in GST)
	net = row.get("net_amount")
	return charged if net is None or abs(net - (row.get("amount") or 0)) < 0.005 else _gst_on(row.get("amount") or 0, row) or charged


def held_rows(rows, info):
	"""The rows whose price is not given to a customer yet."""
	return [r for r in rows if is_blocked(info.get(r.get("item_code"), {}))]


def _without_price(row):
	return {**(row if isinstance(row, dict) else row.as_dict()), **dict.fromkeys(("rate", "amount", "net_amount", "discount_amount", *(f"{t}_amount" for t in GST)), 0)}


def _line(text, rows, qty, info, level):
	"""One printed line made of one or more rows of the quotation. qty = how many of the whole."""
	amount = sum(r.get("amount") or 0 for r in rows)
	before = amount + sum(_taken_off(r) for r in rows)
	gst = sum(_gst(r) for r in rows)
	rates = {sum((r.get(f"{t}_rate") or 0) for t in GST) for r in rows if r.get("rate")}
	open_ = sum(1 for r in rows if not r.get("rate") and not r.get("is_free_item"))
	return {
		"text": text, "level": level, "qty": qty, "rate": before / qty if qty else 0, "amount": amount, "gst": gst, "total": amount + gst,
		"before": before, "discount": round(100 * (before - amount) / before, 2) if before - amount > 0.005 else 0,
		"before_gst": sum(_gst_on((r.get("amount") or 0) + _taken_off(r), r) if _taken_off(r) else _gst(r) for r in rows),
		"charged": sum((r.get(f"{t}_amount") or 0) for r in rows for t in GST),
		"percent": rates.pop() if len(rates) == 1 else None, "unpriced": open_, "priced": open_ < len(rows),
		"code": _code(rows[0], info) if len(rows) == 1 else "", "items": [r.get("item_code") for r in rows],
		"provisional": len(rows) == 1 and bool(rows[0].get("rate")) and _to_confirm(info.get(rows[0].get("item_code"), {})),
	}


def _to_confirm(item):
	"""It has a price, but the price is provisional or the brand's code is missing or not sure: the print says so."""
	return item.get("lantav_price_status") == "Provisional" or item.get("lantav_supply_status") in ("Ask Interio", "Doubt")


def _code(row, info):
	"""The brand's code; "" while there is none, our own number means nothing to the customer."""
	code = row.get("item_code")
	return "" if info.get(code, {}).get("lantav_id") == code else code


def _size(item):
	"""The size of a product that stands alone, as we print it; our own estimate is never printed as a fact."""
	size = item.get("size") or ""
	return "" if "estimate" in size.lower() else size_words(size)


def _groups(rows, key):
	"""Rows with the same key together, in the order the keys first appear."""
	out = {}
	for n, row in enumerate(rows):
		out.setdefault(row.get(key) or f"-{n}", []).append(row)
	return list(out.values())


def arrange_rows(rows, info, ours=False):
	"""info = {item code: {lantav_id, lantav_division, lantav_price_status, lantav_supply_status, lantav_colour, note, size}} -> the products, each with its lines."""
	if not ours and (held := {id(r) for r in held_rows(rows, info)}):
		rows = [_without_price(r) if id(r) in held else r for r in rows]
	products = []
	for no, group in enumerate(_groups(rows, "lantav_set"), 1):
		first = group[0]
		shown = [r for r in group if r is first or r.get("lantav_role") == ACCESSORY]
		pictures = [first.get("lantav_set_picture")] if first.get("lantav_set_picture") else [r.get("image") for r in shown]
		said = [x for x in (first.get("lantav_set_info") or "").split("\n") if x]
		if not any(pictures):
			said = [x.removeprefix("* ") for x in said]  # "* ...": what the picture shows but the price leaves out; no picture, no star
		product = {"no": no, "pictures": [p for p in pictures if p], "brand": first.get("brand"),
		           # said on the paper; not of a row that is no product of ours, for example delivery
		           "no_picture": not any(pictures) and bool(first.get("lantav_set") or info.get(first.get("item_code"), {}).get("lantav_id")),
		           "reference": any(pictures) and bool(any(x.startswith("* ") for x in said) or first.get("lantav_set_reference") if first.get("lantav_set") else any(only_reference({"note": info.get(r.get("item_code"), {}).get("note")}) for r in shown)),
		           "division": info.get(first.get("item_code"), {}).get("lantav_division") or ""}
		if not first.get("lantav_set") or len(group) == 1:
			name = first.get("lantav_set_name") if first.get("lantav_set") else first.get("item_name")
			colour = info.get(first.get("item_code"), {}).get("lantav_colour")
			short = without_colour(name, colour)
			line = _line(name, group, first.get("qty"), info, "product")
			own = [colour if short != name else "", _size(info.get(first.get("item_code"), {}))]
			if first.get("lantav_set") and said:  # one piece of a range: its lines were made when it was chosen
				own = said if any(re.search(r"\dW\b", x) for x in said) else [*said, own[1]]
			products.append({**product, "name": short, "small": [x for x in own if x], "single": line, "lines": [], "whole": line})
			continue
		lines = []
		for section in _groups(group, "lantav_section") if first.get("lantav_section") else [group]:
			head = section[0]
			titled = head.get("lantav_section") and head.get("lantav_section_name")  # a product of one section has no row for it
			if titled:
				qty = (head.get("lantav_set_qty") or 1) * (head.get("lantav_section_qty") or 1)
				lines.append(_line(head.get("lantav_section_name"), section, qty, info, "section"))
				if len(section) == 1:
					continue
			lines += [_line(r.get("lantav_part_name") or r.get("item_name"), [r], r.get("qty"), info, "code" if titled else "part") for r in section]
		products.append({**product, "name": first.get("lantav_set_name"), "small": said, "single": None,
		                 "lines": lines, "whole": _line("Product total", group, first.get("lantav_set_qty") or 1, info, "whole")})
	return products


def read_info(codes, more=()):
	"""{item code: what arrange_rows needs}. more = further fields of the AMV Product; without one, {} stands for an item that did not come from the PIM."""
	from amv_core.amv_products.store import PRODUCT  # here: arrange_rows above works without a database

	found = frappe.get_all("Item", filters={"name": ("in", codes or [""])}, limit_page_length=0,
	                       fields=["name", "lantav_id", "lantav_division", "lantav_price_status", "lantav_supply_status", "lantav_colour", "gst_hsn_code", "lantav_hsn_status"])
	info = {i.name: i for i in found}
	for p in frappe.get_all(PRODUCT, filters={"item": ("in", codes or [""])}, fields=["item", "lantav_note", "lantav_size", *more], limit_page_length=0):
		if p.item in info:  # what the item says itself counts more than the last proposal
			info[p.item] = frappe._dict({**p, **info[p.item], "note": p.lantav_note, "size": p.lantav_size})
	return info


def codes_of(doc):
	return [r.item_code for r in doc.items if r.item_code]


def amv_quotation_products(doc, ours=False, more=()):
	info = read_info(codes_of(doc), more)
	return dressed(arrange_rows(doc.items, info, ours), info)


def amv_quotation_totals(doc, ours=False):
	"""{net, gst, grand, pay} as they stand on the paper: ERPNext's own, for a customer less what has no final price yet."""
	out = {"net": flt(doc.net_total), "gst": flt(doc.total_taxes_and_charges), "grand": flt(doc.grand_total), "pay": flt(doc.rounded_total) or flt(doc.grand_total)}
	held = [] if ours else held_rows(doc.items, read_info(codes_of(doc)))
	if held:
		net = sum(flt(r.get("amount") if r.get("net_amount") is None else r.get("net_amount")) for r in held)
		gst = sum(flt(r.get(f"{t}_amount")) for r in held for t in GST)
		out = {"net": flt(out["net"] - net, 2), "gst": flt(out["gst"] - gst, 2), "grand": flt(out["grand"] - net - gst, 2)}
		out["pay"] = rounded(out["grand"]) if flt(doc.rounded_total) else out["grand"]
	return frappe._dict(out)


def dressed(products, info):
	"""With the brands' logos, and in the form the print layouts read."""
	logos = {b: frappe.db.get_value("Brand", b, "image") for b in {p["brand"] for p in products if p["brand"]}}
	return [frappe._dict({**p, "logo": logos.get(p["brand"]), "lines": [frappe._dict(x) for x in p["lines"]], "whole": frappe._dict(p["whole"]),
	                      "single": frappe._dict(p["single"]) if p["single"] else None}) for p in products]
