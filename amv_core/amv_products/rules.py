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
PRICE_LISTS = {"basic": "Standard Selling", "mrp": "MRP"}  # basic = before GST; mrp = with GST, for reading

TEXT_FIELDS = ("lantav_id", "item_code", "item_name", "item_group", "brand", "stock_uom", "gst_hsn_code",
               "lantav_hsn_status", "lantav_supply_status", "lantav_price_status")
OPTIONAL_TEXT = ("lantav_source_note",)
# what the item IS: only while it stands on no document
IDENTITY = ("item_code", "item_name", "item_group", "brand", "stock_uom")
HSN_FIELDS = ("gst_hsn_code", "lantav_hsn_status")
ALWAYS = ("lantav_supply_status", "lantav_price_status")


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


def _price(row):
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
	                     ("lantav_price_status", PRICE_STATUSES)):
		if fields[key] not in allowed:
			raise FeedError(f"{key} must be one of: {', '.join(allowed)}")
	rows = payload.get("prices") or []
	if not isinstance(rows, list):
		raise FeedError("prices: a list expected")
	prices = [_price(r) for r in rows]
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
	notes = () if current.get("lantav_hsn_status") == HSN_CONFIRMED else OPTIONAL_TEXT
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
