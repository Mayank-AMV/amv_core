"""What is still to be confirmed on a product: the list for the brand. Pure Python: no database, no Frappe.

Such a product is an item like any other and may stand on a quotation with its mark; an order or an invoice waits (order_stop.py). The answer
goes into the product folder and comes back by the feed, then the mark is gone."""

import re

from amv_core.amv_products.configuration import BLOCKED, PART
from amv_core.amv_products.rules import HSN_ESTIMATED

CODE, CODE_CHECK, PRICE, HSN, SIZE, COLOUR, PICTURE, OTHER = WHAT = ("Code", "Code to check", "Price", "HSN", "Size", "Colour", "Picture", "Other")


def _from_note(note):
	"""The feed's note says in words what is open: "size to be confirmed; picture shows another colour"."""
	for part in re.split(r";\s*", note or ""):
		if BLOCKED in part:
			yield OTHER
		elif "to be confirmed" in part:
			words = part.lower()
			yield CODE if words.startswith("code") else COLOUR if "colour" in words else SIZE if "size" in words else OTHER
		elif ": confirm with " in part:  # "tailboard probably in this code: confirm with the brand before the order"
			yield OTHER


def what_is_missing(row):
	"""[words of WHAT], in that order. A part (a door, a body) needs no picture of its own."""
	found = set(_from_note(row.get("lantav_note")))
	if row.get("item_code") == row.get("lantav_id") or row.get("lantav_supply_status") == "Ask Interio":
		found.add(CODE)
	if row.get("lantav_supply_status") == "Doubt":
		found.add(CODE_CHECK)
	if row.get("lantav_price_status") in ("On request", "Provisional") or not (row.get("item") or row.get("basic_rate")):
		found.add(PRICE)
	if not row.get("gst_hsn_code") or row.get("lantav_hsn_status") == HSN_ESTIMATED:
		found.add(HSN)
	if not row.get("image") and not (row.get("lantav_variant") or "").startswith(PART):
		found.add(PICTURE)
	return [x for x in WHAT if x in found]


def lines_that_stop(rows, items, selling):
	"""[(name, why)] of the rows an order or invoice cannot have yet. items = {code: item} of those that came from the PIM; others pass."""
	out = []
	for r in rows:
		item = items.get(r.get("item_code"))
		if not item:
			continue
		why = ["the brand has not confirmed it yet"] if BLOCKED in (item.get("lantav_note") or "") else []
		if item.get("lantav_supply_status") == "Ask Interio" or r.get("item_code") == item.get("lantav_id"):
			why.append("the code is to be confirmed")
		elif item.get("lantav_supply_status") == "Doubt":
			why.append("the code is not sure")
		if selling and not (r.get("rate") or r.get("price_list_rate") or r.get("is_free_item")):
			why.append("the price is to be confirmed")
		if why:
			out.append((r.get("item_name") or r.get("item_code"), " and ".join(why)))
	return out


def papers_came(row):
	"""True once the feed has told which papers the product stands in. Until then nobody may say that it is not in one of them."""
	return any(row.get(f"{name}_name") for name in ("list", "catalogue", "brief"))


NO_PAPER = {"list": "Not in price list", "catalogue": "Not in catalogue", "brief": "No brief"}
NO_SOURCE = "No source data"


def not_in(row):
	"""The papers of the brand this product does not stand in; when nothing is known of any paper, only that is said."""
	return [no for name, no in NO_PAPER.items() if not row.get(f"{name}_name")] if papers_came(row) else [NO_SOURCE]


def paper(row, name):
	"""What the brand wrote in one of its papers, and which paper it is."""
	words, title = row.get(f"{name}_words") or "", row.get(f"{name}_name") or ""
	return f"{words} ({title})" if words and title else title or (NO_PAPER[name] if papers_came(row) else "")


def sheet(rows):
	"""The same list for a spreadsheet: one line per product. `rows` = [(product, its questions)]."""
	out = [["Product", "Size (cm)", "Our number", "Code", "HSN", "Please confirm", "Price list", "Catalogue", "Brief", "Note"]]
	for r, asked in rows:
		own = r.get("item_code") == r.get("lantav_id")
		out.append([r.get("item_name") or "", r.get("lantav_size") or "", r.get("lantav_id") or "", "" if own else r.get("item_code") or "",
		            r.get("gst_hsn_code") or "", " ".join(asked), paper(r, "list"), paper(r, "catalogue"), paper(r, "brief"), r.get("lantav_note") or ""])
	return out