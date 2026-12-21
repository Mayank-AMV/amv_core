"""AMV Products - the rules for an item that comes from the PIM. Pure Python: no database, no Frappe - so they can be tested anywhere.

Owner's rules (Lantav 15.6 Integrations Rule Book C3 + its Integration Procedure part B, 21 Dec 2026):
- a product starts in the PIM; n8n makes the ERPNext item, always DISABLED; only the owner enables it - nothing here ever does;
- the two are matched by our own ID, which never changes;
- code, name, group, brand and unit change only while the item is on no document, else the change is flagged, not made;
- HSN comes from the price list (Provisional) or is estimated from it (Estimated); once Confirmed the feed cannot change it;
- a new price is a new dated row; an old row is never changed.
"""

import re
from datetime import date

HSN_ESTIMATED, HSN_PROVISIONAL, HSN_CONFIRMED = "Estimated", "Provisional", "Confirmed"
HSN_STATUSES = (HSN_ESTIMATED, HSN_PROVISIONAL, HSN_CONFIRMED)
HSN_FROM_FEED = (HSN_ESTIMATED, HSN_PROVISIONAL)  # Confirmed comes only from the brand's purchase invoice
SUPPLY_STATUSES = ("Orderable", "Ask Interio", "Doubt")
PRICE_STATUSES = ("Price list", "Provisional", "On request")
KINDS = ("Fixed", "With parts", "Modular")
PRICE_LISTS = {"basic": "Standard Selling", "mrp": "MRP"}  # basic = before GST; mrp = with GST, for reading

TEXT_FIELDS = ("lantav_id", "item_code", "item_name", "item_group", "brand", "stock_uom", "gst_hsn_code",
               "lantav_hsn_status", "lantav_supply_status", "lantav_price_status", "lantav_kind", "lantav_division",
               "lantav_category", "lantav_product")
OPTIONAL_TEXT = ("lantav_source_note", "lantav_variant", "lantav_colour")
# what the item IS: only while it stands on no document
IDENTITY = ("item_code", "item_name", "item_group", "brand", "stock_uom")
HSN_FIELDS = ("gst_hsn_code", "lantav_hsn_status")
# where the product stands in the PIM: only labels for looking it up, so they always follow the PIM
PLACE = ("lantav_kind", "lantav_division", "lantav_category", "lantav_product", "lantav_variant", "lantav_colour")
ALWAYS = ("lantav_supply_status", "lantav_price_status", *PLACE)
LEVELS = ("brand", "lantav_division", "lantav_category", "item_group")  # the tree above the product; item group = the type


class FeedError(ValueError):
	"""The line cannot be taken; the message says why, in plain words."""


def _text(payload, key, needed=True):
	value = payload.get(key)
	if value is None:
		value = ""
	if not isinstance(value, str):
		raise FeedError(f"{key}: text expected")
	value = re.sub(r"\s+", " ", value).strip()
	if needed and not value:
		raise FeedError(f"{key} is empty")
	if len(value) > 140 and key != "lantav_source_note":
		raise FeedError(f"{key} is longer than 140 characters")
	return value


def check_price(row):
	if not isinstance(row, dict) or set(row) != {"kind", "rate", "valid_from"}:
		raise FeedError("a price needs exactly kind, rate and valid_from")
	if row["kind"] not in PRICE_LISTS:
		raise FeedError(f"unknown kind of price: {row['kind']}")
	rate = row["rate"]
	if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not 0 < rate < 1e9:
		raise FeedError(f"price {row['kind']}: not a sensible amount")
	try:
		valid_from = date.fromisoformat(str(row["valid_from"])).isoformat()
	except ValueError:
		raise FeedError(f"price {row['kind']}: the date must be yyyy-mm-dd") from None
	return {"price_list": PRICE_LISTS[row["kind"]], "rate": round(float(rate), 2), "valid_from": valid_from}


def clean(payload):
	"""The checked line: (fields, prices). Anything unknown is refused - so 'disabled' or a cost can never slip in."""
	if not isinstance(payload, dict):
		raise FeedError("one item expected")
	unknown = set(payload) - set(TEXT_FIELDS) - set(OPTIONAL_TEXT) - {"prices"}
	if unknown:
		raise FeedError("not allowed in the feed: " + ", ".join(sorted(unknown)))
	fields = {k: _text(payload, k) for k in TEXT_FIELDS}
	fields.update({k: _text(payload, k, needed=False) for k in OPTIONAL_TEXT})
	if not re.fullmatch(r"\d{6}|\d{8}", fields["gst_hsn_code"]):
		raise FeedError(f"HSN '{fields['gst_hsn_code']}' is not 6 or 8 digits")
	for key, allowed in (("lantav_hsn_status", HSN_FROM_FEED), ("lantav_supply_status", SUPPLY_STATUSES),
	                     ("lantav_price_status", PRICE_STATUSES), ("lantav_kind", KINDS)):
		if fields[key] not in allowed:
			raise FeedError(f"{key} must be one of: {', '.join(allowed)}")
	rows = payload.get("prices") or []
	if not isinstance(rows, list):
		raise FeedError("prices: a list expected")
	prices = [check_price(r) for r in rows]
	if len({p["price_list"] for p in prices}) != len(prices):
		raise FeedError("the same kind of price twice")
	if prices and fields["lantav_price_status"] == "On request":
		raise FeedError("price status 'On request' but a price is given")
	if not prices and fields["lantav_price_status"] != "On request":
		raise FeedError("no price given - then the price status must be 'On request'")
	return fields, prices


def plan_changes(current, new, used):
	"""What to change on an existing item: (changes, flags). `used` = the item stands on a document (called only if needed)."""
	changes, flags = {}, []
	different = [k for k in IDENTITY if (current.get(k) or "") != new[k]]
	if different:
		if used():
			flags += [f"{k}: the item is on a document - '{current.get(k) or ''}' kept, the feed says '{new[k]}'" for k in different]
		else:
			changes.update({k: new[k] for k in different})
	if current.get("lantav_hsn_status") == HSN_CONFIRMED:
		if current.get("gst_hsn_code") != new["gst_hsn_code"]:
			flags.append(f"HSN {current.get('gst_hsn_code')} is confirmed and kept; the feed says {new['gst_hsn_code']}")
	else:
		changes.update({k: new[k] for k in HSN_FIELDS if (current.get(k) or "") != new[k]})
	# the note says where HSN and price came from: it stays with a confirmed HSN
	notes = () if current.get("lantav_hsn_status") == HSN_CONFIRMED else ("lantav_source_note",)
	for k in ALWAYS + notes:
		if (current.get(k) or "") != new[k]:
			changes[k] = new[k]
	return changes, flags


def plan_price(rows, new):
	"""One kind of price: 'add', 'same' or a flag text. `rows` = the item's rows on that list: [{rate, valid_from}], any order."""
	dated = sorted(((str(r.get("valid_from") or ""), round(float(r["rate"]), 2)) for r in rows))
	if not dated:
		return "add"
	last_date, last_rate = dated[-1]
	if last_rate == new["rate"]:
		return "same"
	if new["valid_from"] > last_date:
		return "add"
	if new["valid_from"] == last_date:
		return f"{new['price_list']}: another price already stands with the same date {last_date} - kept"
	return f"{new['price_list']}: the feed's price list ({new['valid_from']}) is older than the item's ({last_date}) - kept"


# ---- the Products page: what the owner decides ----------------------------------------------------------------------------------

APPROVAL_WAITING, APPROVAL_APPROVED, APPROVAL_OFF = "Waiting", "Approved", "Switched off"
APPROVAL_STATUSES = (APPROVAL_WAITING, APPROVAL_APPROVED, APPROVAL_OFF)
RUN_SILENT_MINUTES = 15  # a run without a new line for this long, and never finished, has stopped


def current_price(rows, today):
	"""The price that counts today: the newest row dated today or before, else the first one coming. None if there is no row."""
	dated = sorted(((str(r.get("valid_from") or ""), round(float(r["rate"]), 2)) for r in rows))
	if not dated:
		return None
	past = [r for r in dated if r[0] <= str(today)]
	return past[-1][1] if past else dated[0][1]


def price_story(rows, today):
	"""One kind of price in time: {rate, since, before, next, next_from}; None where there is nothing. A first price still to come has no rate."""
	dated = sorted(((str(r.get("valid_from") or ""), round(float(r["rate"]), 2)) for r in rows))
	past = [r for r in dated if r[0] <= str(today)]
	coming = [r for r in dated if r[0] > str(today)]
	return {"rate": past[-1][1] if past else None, "since": past[-1][0] or None if past else None, "before": past[-2][1] if len(past) > 1 else None,
	        "next": coming[0][1] if coming else None, "next_from": coming[0][0] if coming else None}


def reasons_to_look(item, basic, mrp):
	"""Why a waiting product must be looked at singly; an empty list = clean, may be approved with its whole type."""
	reasons = []
	if item.get("lantav_supply_status") == "Doubt":
		reasons.append("Code not sure")
	elif item.get("lantav_supply_status") != "Orderable":
		reasons.append("Ask Interio")
	if not item.get("item_code") or item.get("item_code") == item.get("lantav_id"):
		reasons.append("No brand code")
	if item.get("lantav_hsn_status") not in (HSN_PROVISIONAL, HSN_CONFIRMED):
		reasons.append("HSN estimated")
	if item.get("lantav_price_status") == "On request" or not basic:
		reasons.append("No price")
	else:
		if item.get("lantav_price_status") != "Price list":
			reasons.append("Price provisional")
		if not mrp:
			reasons.append("No MRP")
		elif mrp < basic:
			reasons.append("MRP lower than price")
	return reasons


def clean_hsn(value):
	value = re.sub(r"[\s.]", "", str(value or ""))
	if not re.fullmatch(r"\d{6}|\d{8}", value):
		raise FeedError("Enter the 6 or 8 digits of the HSN")
	return value


def clean_reason(value, what="reason"):
	value = re.sub(r"\s+", " ", str(value or "")).strip()
	if len(value) < 3:
		raise FeedError(f"Enter the {what}")
	if len(value) > 500:
		raise FeedError(f"The {what} is longer than 500 characters")
	return value


def run_state(run, now):
	"""One feed run in words. `run`: expected, made, changed, unchanged, refused, finished_on, last_line_on (datetimes)."""
	lines = sum(int(run.get(k) or 0) for k in ("made", "changed", "unchanged", "refused"))
	expected = int(run.get("expected") or 0)
	if run.get("finished_on"):
		return "Finished" if lines == expected else f"Finished, but {lines} of {expected} lines came"
	if (now - run["last_line_on"]).total_seconds() > RUN_SILENT_MINUTES * 60:
		return f"Stopped after {lines} of {expected} lines"
	return "Running"


def line_state(item):
	"""One word for a line: On, Waiting or Off."""
	if not item.get("disabled"):
		return "On"
	return "Waiting" if item.get("lantav_approval") == APPROVAL_WAITING else "Off"


def browse(items, path):
	"""One step of the tree. path = the chosen names, brand first. Above the product: the next names with their counts;
	below the type: the products, each with its lines (variant, colour, code)."""
	if len(path) > len(LEVELS):
		raise FeedError("the tree has no such level")
	here = [i for i in items if all((i.get(level) or "") == name for level, name in zip(LEVELS, path))]
	groups = {}
	for i in here:
		name = i.get(LEVELS[len(path)] if len(path) < len(LEVELS) else "lantav_product") or ""
		groups.setdefault(name, []).append(i)
	out = []
	for name, rows in sorted(groups.items()):
		states = [line_state(r) for r in rows]
		entry = {"name": name, "lines": len(rows), "on": states.count("On"), "waiting": states.count("Waiting"),
		         "products": len({(r.get("item_group"), r.get("lantav_product")) for r in rows})}
		if len(path) == len(LEVELS):
			entry["kind"] = rows[0].get("lantav_kind") or ""
			entry["rows"] = sorted(rows, key=lambda r: (r.get("lantav_variant") or "", r.get("lantav_colour") or "", r.get("item_code") or ""))
		out.append(entry)
	return out
