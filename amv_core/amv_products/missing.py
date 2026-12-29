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
		why = []
		if item.get("lantav_supply_status") == "Ask Interio" or r.get("item_code") == item.get("lantav_id"):
			why.append("the code is to be confirmed")
		elif item.get("lantav_supply_status") == "Doubt":
			why.append("the code is not sure")
		if selling and not (r.get("rate") or r.get("price_list_rate") or r.get("is_free_item")):
			why.append("the price is to be confirmed")
		if why:
			out.append((r.get("item_name") or r.get("item_code"), " and ".join(why)))
	return out


def sheet(rows):
	"""The same list for a spreadsheet: one line per product. `rows` = [(product, its missing words)]."""
	out = [["Product", "Size (cm)", "Our number", "Code", "HSN", "Please confirm", "Note"]]
	for r, missing in rows:
		own = r.get("item_code") == r.get("lantav_id")
		out.append([r.get("item_name") or "", r.get("lantav_size") or "", r.get("lantav_id") or "", "" if own else r.get("item_code") or "",
		            r.get("gst_hsn_code") or "", ", ".join(missing), r.get("lantav_note") or ""])
	return out