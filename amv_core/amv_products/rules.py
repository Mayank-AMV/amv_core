"""AMV Products - the rules for a product that comes from the PIM. Pure Python: no database, no Frappe - so they can be tested anywhere.

Owner's rules (Lantav 15.6 Integrations Rule Book C3 + its Integration Procedure part B, 21 Dec 2026):
- a product starts in the PIM; n8n brings it to AMV Products, where it waits - HSN and price may still be missing;
- unit, HSN, prices and supply status come separately (sent from the PC, or typed by the owner); they too only wait;
- the ERPNext item is made when the owner approves, never before; a new HSN or price of an approved product waits again;
- the two are matched by our own ID, which never changes;
- code, name, group and brand change only while the item is on no document, else the change is flagged, not made;
- an HSN confirmed with the brand's bill or set by the owner cannot be changed by the feed;
- a new price is a new dated row; an old row is never changed.
"""

import base64
import binascii
import hashlib
import re
from datetime import date

HSN_ESTIMATED, HSN_PROVISIONAL, HSN_CONFIRMED, HSN_BY_HAND = "Estimated", "Provisional", "Confirmed", "Set by hand"
HSN_STATUSES = (HSN_ESTIMATED, HSN_PROVISIONAL, HSN_CONFIRMED, HSN_BY_HAND)
HSN_FROM_FEED = (HSN_ESTIMATED, HSN_PROVISIONAL)
HSN_KEPT = (HSN_CONFIRMED, HSN_BY_HAND)  # decided by the brand's bill or by the owner: the feed leaves it alone
SUPPLY_STATUSES = ("Orderable", "Ask Interio", "Doubt")
PRICE_STATUSES = ("Price list", "Provisional", "On request")
COMBINATION = "Combination"  # owner 22 Dec 2026 "Build combinations" (Rule Book 15.6 C8 a): a line + an optional accessory, sold as one
KINDS = ("Fixed", "With parts", "Modular", COMBINATION)
PIECES_MAX = 10
PRICE_LISTS = {"basic": "Standard Selling", "mrp": "MRP"}  # basic = before GST; mrp = with GST, for reading
PRICE_NAMES = {"basic": "Price", "mrp": "MRP"}

# what the item IS: only while it stands on no document
IDENTITY = ("item_code", "item_name", "item_group", "brand")
# where the product stands in the PIM: only labels for looking it up, so they always follow the PIM
PLACE = ("lantav_kind", "lantav_division", "lantav_category", "lantav_product", "lantav_variant", "lantav_colour")
LABELS = ("lantav_supply_status", "lantav_price_status")
LEVELS = ("brand", "lantav_division", "lantav_category", "item_group")  # the tree above the product; item group = the type
MAY_BE_EMPTY = ("lantav_variant", "lantav_colour", "gst_hsn_code", "lantav_hsn_status", "lantav_source_note")
FROM_PIM = ("lantav_id", *IDENTITY, *PLACE)
FACTS = ("lantav_id", "stock_uom", "gst_hsn_code", "lantav_hsn_status", "lantav_source_note", *LABELS)


class FeedError(ValueError):
	"""The line cannot be taken; the message says why, in plain words."""


def _text(payload, key):
	value = payload.get(key)
	if value is None:
		value = ""
	if not isinstance(value, str):
		raise FeedError(f"{key}: text expected")
	value = re.sub(r"\s+", " ", value).strip()
	if not value and key not in MAY_BE_EMPTY:
		raise FeedError(f"{key} is empty")
	if len(value) > 140 and key != "lantav_source_note":
		raise FeedError(f"{key} is longer than 140 characters")
	return value


def _fields(payload, allowed, extra=()):
	if not isinstance(payload, dict):
		raise FeedError("one product expected")
	unknown = set(payload) - set(allowed) - set(extra)
	if unknown:
		raise FeedError("not allowed in the feed: " + ", ".join(sorted(map(str, unknown))))
	return {k: _text(payload, k) for k in allowed}


def _one_of(fields, key, allowed):
	if fields[key] not in allowed:
		raise FeedError(f"{key} must be one of: {', '.join(allowed)}")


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
	return {"kind": row["kind"], "price_list": PRICE_LISTS[row["kind"]], "rate": round(float(rate), 2), "valid_from": valid_from}


def clean_product(payload):
	"""The half from the PIM. Anything unknown is refused - so an HSN, a price or an approval can never slip in here.
	The picture ("image") and a combination's pieces ("pieces") are the extras: clean_picture and clean_pieces read them."""
	fields = _fields(payload, FROM_PIM, ("image", "pieces"))
	_one_of(fields, "lantav_kind", KINDS)
	return fields


def clean_pieces(payload, kind):
	"""A combination's pieces in their order: [{piece_id, item_code, qty}]; [] for any other kind. Each piece is a product of its own
	(our own ID + its code), with a whole amount; a combination is never a piece of itself and has at least two pieces."""
	pieces = payload.get("pieces") if isinstance(payload, dict) else None
	if kind != COMBINATION:
		if pieces not in (None, []):
			raise FeedError("pieces: only a combination has pieces")
		return []
	if not isinstance(pieces, list) or not 2 <= len(pieces) <= PIECES_MAX:
		raise FeedError(f"pieces: a combination needs 2 to {PIECES_MAX} pieces")
	out = []
	for p in pieces:
		if not isinstance(p, dict) or set(p) != {"lantav_id", "item_code", "qty"}:
			raise FeedError("pieces: each piece needs exactly lantav_id, item_code and qty")
		ids = {k: _text(p, k) for k in ("lantav_id", "item_code")}
		qty = p["qty"]
		if isinstance(qty, bool) or not isinstance(qty, int) or not 1 <= qty <= 99:
			raise FeedError(f"pieces: {ids['lantav_id']} needs a whole amount from 1 to 99")
		out.append({"piece_id": ids["lantav_id"], "item_code": ids["item_code"], "qty": qty})
	ids = [p["piece_id"] for p in out]
	if len(set(ids)) != len(ids):
		raise FeedError("pieces: the same piece twice")
	if payload.get("lantav_id") in ids:
		raise FeedError("pieces: a combination cannot be a piece of itself")
	return out


def plan_pieces(current, new):
	"""(new pieces or None, flags). `current` = the pieces that stand, in order. Once the combination is in ERPNext they are kept."""
	key = lambda rows: [(r["piece_id"], r["item_code"], int(r["qty"])) for r in rows]
	if key(current["pieces"]) == key(new):
		return None, []
	if current.get("item"):
		words = " + ".join(f"{p['qty']} x {p['item_code']}" for p in new)
		return None, [f"pieces: the combination is in ERPNext - kept; the feed says {words}"]
	return new, []


# the line's main picture (owner 22 Dec 2026 "Add pictures first"; Rule Book 15.6 C3): sent as text (base64) with the line
PICTURE_KINDS = {"png": b"\x89PNG\r\n\x1a\n", "jpg": b"\xff\xd8\xff", "jpeg": b"\xff\xd8\xff", "webp": b"RIFF"}
PICTURE_MAX = 5 * 1024 * 1024


def clean_picture(payload):
	"""None (the line has no picture) or {name, content (bytes), check}. The content must really be the picture its name says."""
	image = payload.get("image") if isinstance(payload, dict) else None
	if image is None:
		return None
	if not isinstance(image, dict) or set(image) != {"name", "data"}:
		raise FeedError("image: name and data expected")
	name = str(image["name"] or "").strip()
	ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
	if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,139}", name) or ext not in PICTURE_KINDS:
		raise FeedError(f"image: the name '{name[:60]}' is not a picture name (png, jpg, webp)")
	try:
		content = base64.b64decode(str(image["data"]), validate=True)
	except (ValueError, binascii.Error):
		raise FeedError("image: the data is not readable") from None
	if not content or len(content) > PICTURE_MAX:
		raise FeedError("image: empty or larger than 5 MB")
	if not content.startswith(PICTURE_KINDS[ext]) or (ext == "webp" and content[8:12] != b"WEBP"):
		raise FeedError(f"image: {name} is not a {ext} picture")
	return {"name": name, "content": content, "check": hashlib.md5(content).hexdigest()}


def clean_facts(payload):
	"""The half from the price list: (fields, prices). The HSN may be missing; then its status is empty too."""
	fields = _fields(payload, FACTS, ("prices",))
	if fields["gst_hsn_code"]:
		if not re.fullmatch(r"\d{6}|\d{8}", fields["gst_hsn_code"]):
			raise FeedError(f"HSN '{fields['gst_hsn_code']}' is not 6 or 8 digits")
		_one_of(fields, "lantav_hsn_status", HSN_FROM_FEED)
	elif fields["lantav_hsn_status"]:
		raise FeedError("an HSN status but no HSN")
	_one_of(fields, "lantav_supply_status", SUPPLY_STATUSES)
	_one_of(fields, "lantav_price_status", PRICE_STATUSES)
	rows = payload.get("prices") or []
	if not isinstance(rows, list):
		raise FeedError("prices: a list expected")
	prices = [check_price(r) for r in rows]
	if len({p["kind"] for p in prices}) != len(prices):
		raise FeedError("the same kind of price twice")
	if prices and fields["lantav_price_status"] == "On request":
		raise FeedError("price status 'On request' but a price is given")
	if not prices and fields["lantav_price_status"] != "On request":
		raise FeedError("no price given - then the price status must be 'On request'")
	return fields, prices


def _different(current, new, keys):
	return {k: new[k] for k in keys if (current.get(k) or "") != new[k]}


def plan_product(current, new, used):
	"""What the PIM changes on a known product: (changes, flags). `used` = its item stands on a document (called only if needed)."""
	changes, flags = _different(current, new, PLACE), []
	identity = _different(current, new, IDENTITY)
	if identity and used():
		flags = [f"{k}: the item is on a document - '{current.get(k) or ''}' kept, the feed says '{v}'" for k, v in identity.items()]
	else:
		changes.update(identity)
	return changes, flags


def plan_facts(current, new):
	"""What unit, HSN and labels change on a product: (changes, flags). An empty HSN never wipes one that is there."""
	changes, flags = _different(current, new, ("lantav_supply_status",)), []
	if new["lantav_price_status"] != "On request" or not current.get("basic_rate"):  # a price that is there is not made "On request"
		changes.update(_different(current, new, ("lantav_price_status",)))
	unit = _different(current, new, ("stock_uom",))
	if unit and current.get("item"):
		flags.append(f"stock_uom: the item exists - '{current.get('stock_uom')}' kept, the feed says '{new['stock_uom']}'")
	else:
		changes.update(unit)
	if current.get("lantav_hsn_status") in HSN_KEPT:
		if new["gst_hsn_code"] and current.get("gst_hsn_code") != new["gst_hsn_code"]:
			how = "confirmed" if current.get("lantav_hsn_status") == HSN_CONFIRMED else "set by hand"
			flags.append(f"HSN {current.get('gst_hsn_code')} is {how} and kept; the feed says {new['gst_hsn_code']}")
	elif new["gst_hsn_code"]:
		changes.update(_different(current, new, ("gst_hsn_code", "lantav_hsn_status", "lantav_source_note")))
	return changes, flags


def proposed_price(product, kind):
	"""The price that stands on the AMV Product itself, or None."""
	rate = product.get(f"{kind}_rate")
	if not rate:
		return None
	return {"kind": kind, "price_list": PRICE_LISTS[kind], "rate": round(float(rate), 2), "valid_from": str(product.get(f"{kind}_from") or "")}


def waiting_change(product, hsn, rows):
	"""An approved product: what is proposed on it and not yet in ERPNext, in words; '' = nothing. `rows` = ERPNext's prices per kind."""
	words = []
	if product.get("gst_hsn_code") and product.get("gst_hsn_code") != hsn:
		words.append(f"HSN {hsn} -> {product.get('gst_hsn_code')}")
	for kind in PRICE_LISTS:
		new = proposed_price(product, kind)
		if new and plan_price(rows.get(kind) or [], new) == "add":
			last = max(rows.get(kind) or [], key=lambda r: str(r.get("valid_from") or ""), default=None)
			now = f"{float(last['rate']):.2f}" if last else "none"
			words.append(f"{PRICE_NAMES[kind]} {now} -> {new['rate']:.2f} from {new['valid_from']}")
	return "; ".join(words)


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
HSN_MISSING = "HSN missing"  # the one reason that cannot be waved through
PIECES_WAITING = "Approve its pieces first"  # a combination: every piece must be an ERPNext item before it (cannot be waved through)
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
	if not item.get("gst_hsn_code"):
		reasons.append(HSN_MISSING)
	if item.get("lantav_supply_status") == "Doubt":
		reasons.append("Code not sure")
	elif not item.get("lantav_supply_status"):
		reasons.append("No supply status")
	elif item.get("lantav_supply_status") != "Orderable":
		reasons.append("Ask Interio")
	if item.get("lantav_kind") == COMBINATION:  # its code is our own ID by rule; its pieces carry the brand's codes
		if item.get("pieces_waiting"):
			reasons.append(PIECES_WAITING + ": " + ", ".join(item["pieces_waiting"]))
	elif not item.get("item_code") or item.get("item_code") == item.get("lantav_id"):
		reasons.append("No brand code")
	if item.get("gst_hsn_code") and item.get("lantav_hsn_status") not in (HSN_PROVISIONAL, *HSN_KEPT):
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


GST_NO_RATE = "No GST rate on the HSN"  # the HSN has no tax rule in ERPNext: an invoice would add no GST


def rates_today(rows, today):
	"""The GST rates (in %) an HSN carries today. rows = its tax rules: [{rate, valid_from}]; the newest date on or before today
	counts; several rates on that date (rules by price range) are all given, smallest first. [] = no rule."""
	past = [(str(r.get("valid_from") or ""), float(r["rate"])) for r in rows if r.get("rate") is not None and str(r.get("valid_from") or "") <= str(today)]
	if not past:
		return []
	newest = max(d for d, _rate in past)
	return sorted({rate for d, rate in past if d == newest})


def gst_check(rates, basic, mrp):
	"""GST of a product: does price before GST + the HSN's GST give its MRP? -> {rate, implied, fits, reason}.
	rate = the HSN's rate in words ('18 %'); implied = the % that MRP holds over the price; fits = True / False / None (nothing to
	compare); reason = '' or why the owner should look. Within a rupee (or 0.1 %) counts as fitting: the price list rounds."""
	implied = round((mrp / basic - 1) * 100, 2) if basic and mrp else None
	if not rates:
		return {"rate": "", "implied": implied, "fits": None, "reason": GST_NO_RATE}
	words = " / ".join(f"{r:g}" for r in rates) + " %"
	if implied is None or mrp < basic:  # no price, or the MRP is wrong anyway (its own reason)
		return {"rate": words, "implied": implied, "fits": None, "reason": ""}
	fits = any(abs(mrp - basic * (1 + r / 100)) <= max(1.0, mrp * 0.001) for r in rates)
	return {"rate": words, "implied": implied, "fits": fits, "reason": "" if fits else f"MRP does not fit GST {words}"}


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
	"""One word for a line: On (an ERPNext item, switched on), Waiting (for the owner) or Off."""
	if item.get("lantav_approval") == APPROVAL_WAITING:
		return "Waiting"
	return "On" if item.get("item") and not item.get("disabled") else "Off"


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
			# the product's own kind; its combinations stand after its lines (owner 22 Dec 2026 "Build combinations")
			entry["kind"] = next((r.get("lantav_kind") for r in rows if r.get("lantav_kind") != COMBINATION), rows[0].get("lantav_kind")) or ""
			entry["rows"] = sorted(rows, key=lambda r: (r.get("lantav_kind") == COMBINATION, r.get("lantav_variant") or "",
			                                            r.get("lantav_colour") or "", r.get("item_code") or ""))
		out.append(entry)
	return out
