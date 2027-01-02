"""AMV Products - the rules for a product that comes from the PIM. Pure Python: no database, no Frappe - so they can be tested anywhere.

Owner's rules (Lantav 15.6 Integrations Rule Book C3 + its Integration Procedure part B, 21 Dec 2026):
- a product starts in the PIM; n8n brings it to AMV Products, where it waits - HSN and price may still be missing;
- unit, HSN, prices and supply status come separately (sent from the PC, or typed by the owner); they too only wait;
- the ERPNext item is made when the owner approves, never before; a new HSN or price of an approved product waits again;
- the two are matched by our own ID, which never changes;
- code, name and brand change only while the item is on no document, else the change is flagged, not made;
- the type (ERPNext's item group) and the range only sort the products, so they always follow the PIM (owner 1 Jan 2027);
- an HSN confirmed with the brand's bill or set by the owner cannot be changed by the feed;
- a new price is a new dated row; an old row is never changed.
"""

import base64
import binascii
import hashlib
import json
import re
from collections import Counter
from datetime import date

HSN_ESTIMATED, HSN_PROVISIONAL, HSN_CONFIRMED, HSN_BY_HAND = "Estimated", "Provisional", "Confirmed", "Set by hand"
HSN_STATUSES = (HSN_ESTIMATED, HSN_PROVISIONAL, HSN_CONFIRMED, HSN_BY_HAND)
HSN_FROM_FEED = (HSN_ESTIMATED, HSN_PROVISIONAL)
HSN_KEPT = (HSN_CONFIRMED, HSN_BY_HAND)  # decided by the brand's bill or by the owner: the feed leaves it alone
SUPPLY_STATUSES = ("Orderable", "Ask Interio", "Doubt")
PRICE_STATUSES = ("Price list", "Provisional", "On request")
KINDS = ("Fixed", "With parts", "Modular")
PRICE_LISTS = {"basic": "Standard Selling", "mrp": "MRP"}  # basic = before GST; mrp = with GST, for reading
PRICE_NAMES = {"basic": "Price", "mrp": "MRP"}

# what the item IS: only while it stands on no document
IDENTITY = ("item_code", "item_name", "item_group", "brand")
# where the product stands in the PIM: only labels for looking it up, so they always follow the PIM
PLACE = ("lantav_kind", "lantav_division", "lantav_category", "lantav_range", "lantav_product", "lantav_variant", "lantav_colour")
LABELS = ("lantav_supply_status", "lantav_price_status")
LEVELS = ("brand", "lantav_division", "lantav_category", "item_group")  # the tree above the product; item group = the type
MAY_BE_EMPTY = ("lantav_range", "lantav_variant", "lantav_colour", "gst_hsn_code", "lantav_hsn_status", "lantav_source_note")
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
	The picture ("image") is the one extra: clean_picture reads it."""
	fields = _fields(payload, FROM_PIM, ("image",))
	_one_of(fields, "lantav_kind", KINDS)
	return fields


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


# what may be put together, and how the whole is called on the quotation; from the same feed files as the PIM (the PIM keeps the links
# without the "+" between two choices, so they are sent here from the file itself)
FITS = ("lantav_size", "lantav_needs", "lantav_goes_with", "lantav_optional", "lantav_accessory_for", "quote_name", "quote_words", "lantav_note")
LINKS = ("lantav_needs", "lantav_goes_with", "lantav_optional", "lantav_accessory_for")
# the codes inside one code; only changed when they are sent, because a purchase bill brings piece codes too
INSIDE = {"lantav_made_of": r"[A-Za-z0-9-]+( \+ [A-Za-z0-9-]+)*", "lantav_piece_codes": r"[A-Za-z0-9-]+( [^<>\n]+)?(\n[A-Za-z0-9-]+( [^<>\n]+)?)*"}


def parts_inside(rec):
	"""{id: pieces}: the parts a complete code is made of; empty for a code that is a part itself."""
	return Counter(i for i in (rec.get("made_of") or "").split(" + ") if i)


def pieces_in(text):
	"""One line per package, "CODE" or "CODE what is in it" -> [{code, name}]. The name stands only where the brand's annexure says what the package holds."""
	return [{"code": line.split()[0], "name": " ".join(line.split()[1:])} for line in (text or "").splitlines() if line.strip()]


def pieces_text(pieces):
	return "\n".join(f"{p['code']} {p['name']}".strip() for p in pieces)


def newer_pieces(now, said):
	"""The pieces after this bill, None when it says nothing new. A bill without names never takes away a name that is known."""
	known = {p["code"]: p["name"] for p in now}
	new = [{"code": p["code"], "name": p["name"] or known.get(p["code"], "")} for p in said]
	return new if new and new != now else None


def clean_fits(payload):
	"""(own ID, fields). Every field may be empty; a link field holds nothing but own IDs, "/", "+" and "&"."""
	if not isinstance(payload, dict) or set(payload) - {"lantav_id", *FITS, *INSIDE}:
		raise FeedError("fits: only lantav_id, " + ", ".join((*FITS, *INSIDE)))
	fields = {}
	for key in ("lantav_id", *FITS, *(k for k in INSIDE if k in payload)):
		value = payload.get(key) or ""
		if not isinstance(value, str) or len(value) > 20000:
			raise FeedError(f"{key}: text expected")
		fields[key] = pieces_text(pieces_in(value)) if key == "lantav_piece_codes" else re.sub(r"\s+", " ", value).strip()
	for key in LINKS:
		if fields[key] and not re.fullmatch(r"[A-Za-z0-9-]+( [/+&] [A-Za-z0-9-]+)*", fields[key]):
			raise FeedError(f"{key}: not a list of own IDs")
	for key, pattern in INSIDE.items():
		if fields.get(key) and not re.fullmatch(pattern, fields[key]):
			raise FeedError(f"{key}: not a list of codes")
	if fields["quote_words"]:
		try:
			words = json.loads(fields["quote_words"])
		except ValueError:
			raise FeedError("quote_words: not readable") from None
		if not isinstance(words, dict):
			raise FeedError("quote_words: names and words expected")
	return fields.pop("lantav_id"), fields


# where a product stands in the brand's own papers, for our questions to it: what is written there, and which paper it is
SOURCES = ("list_words", "list_name", "catalogue_words", "catalogue_name", "brief_words", "brief_name")


def clean_sources(payload):
	"""(own ID, fields). Every field may be empty; the words never stand without the name of their paper."""
	if not isinstance(payload, dict) or set(payload) - {"lantav_id", *SOURCES}:
		raise FeedError("sources: only lantav_id, " + ", ".join(SOURCES))
	fields = {}
	for key in ("lantav_id", *SOURCES):
		value = payload.get(key) or ""
		if not isinstance(value, str) or len(value) > 500:
			raise FeedError(f"{key}: short text expected")
		fields[key] = re.sub(r"\s+", " ", value).strip()
	for key in ("list", "catalogue", "brief"):
		if fields[f"{key}_words"] and not fields[f"{key}_name"]:
			raise FeedError(f"{key}_words: the name of the paper is missing")
	return fields.pop("lantav_id"), fields


def _different(current, new, keys):
	return {k: new[k] for k in keys if (current.get(k) or "") != new[k]}


def plan_product(current, new, used):
	"""What the PIM changes on a known product: (changes, flags). `used` = its item stands on a document (called only if needed).
	Type and name always follow: a document keeps its own copy of the name, a bill also the supplier's name (owner 2 Jan 2027). Code and brand are kept."""
	changes, flags = _different(current, new, PLACE), []
	identity = _different(current, new, IDENTITY)
	for key in ("item_group", "item_name"):
		if key in identity:
			changes[key] = identity.pop(key)
	if "item_code" in identity and current.get("item_code") == current.get("lantav_id"):
		changes["item_code"] = identity.pop("item_code")  # our own number was only standing in for the brand's code (on quotations at most)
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
HSN_MISSING = "HSN missing"
CODE_OPEN, CODE_UNSURE, PRICE_OPEN, HSN_OPEN, PRICE_PROVISIONAL = "Code to be confirmed", "Code not sure", "Price to be confirmed", "HSN estimated", "Price provisional"
# not known yet, which is no mistake: the product may become an item and carries the mark. Every other reason is an error and is never approved
OPEN_REASONS = (CODE_OPEN, CODE_UNSURE, PRICE_OPEN, HSN_OPEN, PRICE_PROVISIONAL)
CLEAN, CONFIRM, CHANGE, ERROR = DECISIONS = ("clean", "confirm", "change", "error")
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
	"""What is not known yet or wrong on a product; an empty list = clean. decision() says which of the two."""
	reasons = []
	if not item.get("gst_hsn_code"):
		reasons.append(HSN_MISSING)
	if item.get("lantav_supply_status") == "Doubt":
		reasons.append(CODE_UNSURE)
	elif not item.get("lantav_supply_status"):
		reasons.append("No supply status")
	if item.get("lantav_supply_status") == "Ask Interio" or not item.get("item_code") or item.get("item_code") == item.get("lantav_id"):
		reasons.append(CODE_OPEN)
	if item.get("gst_hsn_code") and item.get("lantav_hsn_status") not in (HSN_PROVISIONAL, *HSN_KEPT):
		reasons.append(HSN_OPEN)
	if item.get("lantav_price_status") == "On request" or not basic:
		reasons.append(PRICE_OPEN)
	else:
		if item.get("lantav_price_status") != "Price list":
			reasons.append(PRICE_PROVISIONAL)
		if not mrp:
			reasons.append("No MRP")
		elif mrp < basic:
			reasons.append("MRP lower than price")
	return reasons


def decision(reasons, change=""):
	"""The group a waiting line stands in: an error is never approved, whatever else is on it."""
	if any(x not in OPEN_REASONS for x in reasons):
		return ERROR
	return CHANGE if change else CONFIRM if reasons else CLEAN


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
			entry.update({"kind": rows[0].get("lantav_kind") or "", "range": rows[0].get("lantav_range") or ""})
			entry["rows"] = sorted(rows, key=lambda r: (r.get("lantav_variant") or "", r.get("lantav_colour") or "", r.get("item_code") or ""))
		out.append(entry)
	return out
