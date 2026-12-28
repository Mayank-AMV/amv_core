"""What may be put together on a quotation, and how the whole is called. No database, no Frappe - so it can be tested anywhere.

Owner's rules (Lantav 15.6 Integrations Rule Book C8 b, 22-28 Dec 2026):
- every part is an item of its own; the full product, a configuration and its sections exist only on the quotation;
- a compulsory part cannot be left out, and only what fits is offered;
- one number, one full name, the parts under it; a modular product has sections, each with its parts.

A product (rec) is a dict: id, name, product, variant, colour, kind, size, needs, goes_with, optional, accessory_for, quote_name, words, note.
Which parts fit is data from the feed, never written here: "A / B" = choose one, "+" = the next choice."""

import re

PART = "part: "
BLOCKED = "not quoted until"  # the feed's note on a code the brand has not confirmed
MODULAR = "Modular"
MAIN, CHOSEN, ACCESSORY = "Main", "Part", "Accessory"


class NotPossible(ValueError):
	"""The choice cannot be quoted; the message says why, in plain words."""


def split_links(text):
	"""'A / B + C' -> [['A', 'B'], ['C']]"""
	return [list(dict.fromkeys(choice.split(" / "))) for choice in (text or "").split(" + ") if choice]


def is_part(rec):
	return (rec.get("variant") or "").startswith(PART)


def is_accessory(rec):
	return bool(rec.get("accessory_for"))


def is_blocked(rec):
	return BLOCKED in (rec.get("note") or "")


def is_loose(rec):
	"""A part that nothing starts with: a gas lift, a set of doors. An accessory may also be sold alone."""
	return is_part(rec) and not is_accessory(rec) and not (rec.get("needs") or rec.get("goes_with"))


def plain_variant(rec):
	return (rec.get("variant") or "").removeprefix(PART)


def steps(rec, accessories=()):
	"""What is chosen after this product, in order: [{required, role, options}]. accessories = the products that may name this one."""
	out = [{"required": True, "role": CHOSEN, "options": o} for o in split_links(rec.get("needs"))]
	# a body needs its doors; a seat that is sold alone only MAY stand beside another one
	out += [{"required": is_part(rec), "role": CHOSEN, "options": o} for o in split_links(rec.get("goes_with"))]
	out += [{"required": False, "role": CHOSEN, "options": o} for o in split_links(rec.get("optional"))]
	by_variant = {}
	for a in accessories:
		if any(rec["id"] in choice for choice in split_links(a.get("accessory_for"))):
			by_variant.setdefault(plain_variant(a), []).append(a["id"])
	return out + [{"required": False, "role": ACCESSORY, "options": ids} for ids in by_variant.values()]


def label(options):
	"""The heading of one choice: what all options have in common."""
	names = list(dict.fromkeys(plain_variant(o) for o in options))
	if len(names) == 1:
		return names[0]
	common = names[0].split(" ")
	for name in names[1:]:
		words = name.split(" ")
		common = [w for w in common if w in words]
	return " ".join(common).partition(",")[0].strip() or "Choose one"


def option_text(option, options):
	"""One option in its list: the colour when that is all that differs, else what it is."""
	names = {plain_variant(o) for o in options}
	return option.get("colour") if len(names) == 1 and option.get("colour") else option["name"]


def arrange(ids, recs, accessories=(), alone=False):
	"""The chosen products of one set or section, the main one first -> [(id, role)] in the order they are printed.
	Refuses a missing compulsory part and anything that does not fit. alone = a part may stand by itself (a section of a modular product)."""
	if not ids:
		raise NotPossible("Nothing chosen")
	left, main = list(ids[1:]), recs[ids[0]]
	if is_loose(main) and not alone:
		raise NotPossible(f"{main['name']} is a part, not a product of its own")
	out = [(main["id"], MAIN)]
	extras = []

	def follow(rec):
		for step in steps(rec, accessories):
			hit = next((i for i in left if i in step["options"]), None)
			if hit is None:
				if step["required"]:
					raise NotPossible(f"{rec['name']} needs one of: {label([recs[o] for o in step['options'] if o in recs] or [rec])}")
				continue
			left.remove(hit)
			(extras if step["role"] == ACCESSORY else out).append((hit, step["role"]))
			follow(recs[hit])

	follow(main)
	if left:
		raise NotPossible(f"{recs[left[0]]['name']} does not fit {main['name']}")
	for i, _role in (*out, *extras):
		if is_blocked(recs[i]):
			raise NotPossible(f"{recs[i]['name']}: {recs[i]['note']}")
	return out + extras


# ---------- names and sizes ----------

def size_words(size):
	"""'288.6 x 224.6 x 135.8' -> '288.6W x 224.6D, 135.8H'; anything else stays as it is."""
	m = re.fullmatch(r"([\d.]+) x ([\d.]+) x ([\d.]+)", (size or "").strip())
	return f"{m[1]}W x {m[2]}D, {m[3]}H" if m else (size or "")


def _joined(words):
	return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def words_of(rows, recs):
	"""Every word the chosen products bring for the full name; the first one counts."""
	out = {}
	for i, _role in rows:
		for k, v in (recs[i].get("words") or {}).items():
			out.setdefault(k, v)
	return out


class _Open(dict):
	def __missing__(self, key):
		raise KeyError(key)


def set_name(rows, recs):
	"""(full name, sure) of one product with its parts and accessories. The name comes from the feed (quote_name, filled by the words of
	the chosen parts). Without one: the names joined, and sure = False, so the window asks to look at it."""
	main = recs[rows[0][0]]
	parts = [recs[i] for i, role in rows[1:] if role == CHOSEN]
	extras = [recs[i] for i, role in rows if role == ACCESSORY]
	sure = True
	try:
		name = (main.get("quote_name") or "").format_map(_Open(words_of(rows, recs)))
	except (KeyError, ValueError, IndexError):
		name = ""
	if not name:
		sure = not parts
		name = " + ".join([main["name"], *(p["name"] for p in parts)])
	if extras:
		known = [(a.get("words") or {}).get("with") for a in extras]
		sure = sure and all(known)
		name += " with " + _joined([k or plain_variant(a).lower() for k, a in zip(known, extras)])
	return name, sure


def set_info(rows, recs):
	"""The small grey lines under the full name."""
	main = recs[rows[0][0]]
	lines = [size_words(main.get("size"))] if len(rows) > 1 else []
	return [x for x in (*lines, (main.get("words") or {}).get("note")) if x]


def set_picture(rows, recs):
	"""The one picture that shows the product WITH its only accessory (the feed's words say so: "shows_all"), else "" - then the
	pictures of the product and its accessories stand side by side."""
	extras = [recs[i] for i, role in rows if role == ACCESSORY]
	if len(extras) == 1 and (extras[0].get("words") or {}).get("shows_all"):
		return extras[0].get("image") or ""
	return ""


def section_name(rows, recs):
	"""(name of a section with its size, sure)."""
	main = recs[rows[0][0]]
	words = main.get("words") or {}
	name = words.get("section") or main["name"]
	size = _size(words)
	return (f"{name}, {size}" if size else name), bool(words.get("section")) or len(rows) == 1


def _size(words):
	w, d, h = (words.get(k) for k in ("w", "d", "h"))
	return f"{w:g}W x {d:g}D, {h:g}H" if w and d and h else ""


def configuration(product, sections, recs):
	"""(full name, small lines, sure) of a modular product. sections = [(rows, qty)].
	Colours are named when they are the same all over; the size when every section has one."""
	mains = [(words_of(rows, recs), rows, qty) for rows, qty in sections]
	shorts = []
	for words, rows, qty in mains:
		short = words.get("short") or plain_variant(recs[rows[0][0]])
		shorts.append(f"{qty:g} x {short}" if qty > 1 else short)
	name = f"{product}, " + " + ".join(shorts)
	fronts = {w.get("doors") for w, _rows, _qty in mains}
	bodies = {w.get("body") for w, _rows, _qty in mains}
	if len(fronts) == 1 and len(bodies) == 1 and None not in (*fronts, *bodies):
		name += f" ({fronts.pop()} doors, {bodies.pop()} body)"
	own = [((recs[rows[0][0]].get("words") or {}), qty) for _w, rows, qty in mains]
	info = []
	if all(_size(w) for w, _qty in own) and any(not w.get("on_top") for w, _qty in own):
		floor = [(w, q) for w, q in own if not w.get("on_top")]
		top = max((w["h"] for w, _q in own if w.get("on_top")), default=0)
		info = [_size({"w": sum(w["w"] * q for w, q in floor), "d": max(w["d"] for w, _q in own), "h": max(w["h"] for w, _q in floor) + top})]
	return name, info, all(w.get("short") for w, _rows, _qty in mains)
