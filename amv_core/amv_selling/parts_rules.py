"""What may be put together on a quotation, and how the whole is called. No database, no Frappe - so it can be tested anywhere.

Owner's rules (Lantav 15.6 Integrations Rule Book C8 b, 22-28 Dec 2026):
- every part is an item of its own; the full product, a configuration and its sections exist only on the quotation;
- a compulsory part cannot be left out, and only what fits is offered;
- one number, one full name, the parts under it; a modular product has sections, each with its parts.

A product (rec) is a dict: id, name, product, variant, colour, kind, size, needs, goes_with, optional, accessory_for, quote_name, words, note.
Which parts fit is data from the feed, never written here: "A / B" = choose one, "+" = the next choice."""

import re

from amv_core.amv_products.configuration import BLOCKED, PART, split_links

MODULAR = "Modular"
MAIN, CHOSEN, ACCESSORY = "Main", "Part", "Accessory"


class NotPossible(ValueError):
	"""The choice cannot be quoted; the message says why, in plain words."""


def is_part(rec):
	return (rec.get("variant") or "").startswith(PART)


def is_accessory(rec):
	return bool(rec.get("accessory_for"))


def is_blocked(rec):
	return BLOCKED in (rec.get("note") or "")


def is_loose(rec):
	"""A part that nothing starts with: a gas lift, a set of doors, and one the feed marks as standing only inside another (word "inside"), also when it
	brings a part of its own. An accessory may also be sold alone."""
	inside = (rec.get("words") or {}).get("inside")
	return is_part(rec) and not is_accessory(rec) and bool(inside or not (rec.get("needs") or rec.get("goes_with")))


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


def _values(rows, recs, key):
	return [recs[i]["words"][key] for i, _role in rows if (recs[i].get("words") or {}).get(key)]


def _one(values):
	"""The value all share; of colours the one that holds the others ("A + B" holds A and B). "" = they differ, None = there is none."""
	found = list(dict.fromkeys(values))
	if not found:
		return None
	return next((c for c in found if all(o == c or o in c.split(" + ") for o in found)), "")


def colours(rows, recs):
	"""The colour of the whole: only what is the same all over, else "" - then each row under the name shows its own."""
	doors, body, whole = (_one(_values(rows, recs, key)) for key in ("doors", "body", "colour"))
	if "" in (doors, body):
		return ""
	if doors and body and doors != body:
		return f"{doors} doors, {body} body"
	return doors or body or whole or ""


def without_colour(name, colour):
	"""The colour stands on a small line of its own under the name, so it leaves the end of the name."""
	return (name or "").removesuffix(f" ({colour})") if colour else name or ""


def _filled(text, rows, recs):
	"""A pattern of the feed with the words of the chosen parts in its places; "" when a word is missing."""
	try:
		return (text or "").format_map(_Open(words_of(rows, recs)))
	except (KeyError, ValueError, IndexError):
		return ""


def set_look(rows, recs):
	"""The colour line under the full name: the feed's pattern (word "look"), the common colour of a run, else the product's own colour."""
	main = recs[rows[0][0]]
	look = (main.get("words") or {}).get("look")
	if look:
		return _filled(look, rows, recs)
	if _is_run(rows, recs):
		return colours([row for row in rows if row[1] != ACCESSORY], recs)
	return main.get("colour") or "" if main.get("quote_name") or without_colour(main["name"], main.get("colour")) != main["name"] else ""


def set_name(rows, recs):
	"""(full name without its colour, sure) of one product with its parts and accessories. The name comes from the feed (quote_name, filled by the words of
	the chosen parts); pieces that each have a short name make a run. Else: the names joined, and sure = False, so the window asks to look at it."""
	main = recs[rows[0][0]]
	extras = [recs[i] for i, role in rows if role == ACCESSORY or (role == CHOSEN and (recs[i].get("words") or {}).get("with"))]
	parts = [recs[i] for i, role in rows[1:] if role == CHOSEN and recs[i] not in extras]
	sure = True
	name = _filled(main.get("quote_name"), rows, recs)
	if not name and _is_run(rows, recs):
		name = _run_name(main["product"], _run(rows), recs)
	if not name:
		sure = not parts
		name = " + ".join([main["name"], *(p["name"] for p in parts)]) if parts else without_colour(main["name"], main.get("colour"))
	if extras:
		known = [(a.get("words") or {}).get("with") for a in extras]
		sure = sure and all(known)
		name += (" and " if " with " in name else " with ") + _joined([k or plain_variant(a).lower() for k, a in zip(known, extras)])
	return name, sure


def set_info(rows, recs):
	"""The small grey lines under the full name: colour, size, note."""
	main = recs[rows[0][0]]
	lines = [set_look(rows, recs)]
	if len(rows) > 1:
		lines += [_overall(_run(rows), recs) if _is_run(rows, recs) else size_words(words_of(rows, recs).get("size") or main.get("size"))]
	return [x for x in (*lines, (main.get("words") or {}).get("note")) if x]


def _is_run(rows, recs):
	"""Pieces that stand side by side and are sold one by one, such as a sofa: each is its own section of the name."""
	pieces = [i for i, role in rows if role != ACCESSORY]
	return len(pieces) > 1 and not recs[pieces[0]].get("quote_name") and all((recs[i].get("words") or {}).get("short") for i in pieces)


def _run(rows):
	return [([(i, role)], 1) for i, role in rows if role != ACCESSORY]

def set_picture(rows, recs):
	"""The one picture that shows the product WITH its only accessory (the feed's words say so: "shows_all"), else "" - then the
	pictures of the product and its accessories stand side by side."""
	extras = [recs[i] for i, role in rows if role == ACCESSORY]
	if len(extras) == 1 and (extras[0].get("words") or {}).get("shows_all"):
		return extras[0].get("image") or ""
	return ""


# ---------- a run of sections: the words come from the feed ----------
#   range = what the whole is called · section = its row · short = its place in the full name · w, d, h = its size (cm)
#   on_top = stands on another section · wall = hangs, so the height of the whole is not known · corner = the run turns here
#   aw = width of an armrest, added to the width of the whole; whole_d = depth of the finished piece, when it is more than the seat's
#   alone = a piece with both its arms: stands beside the others, not joined, so there is no size of the whole
#   end = left / right: first or last in the run · arm = left / right armrest, arm_name = its design · extra = never in the name

def _tops(rows, recs):
	"""What stands on top inside a section."""
	return [recs[i]["words"] for i, _role in rows[1:] if (recs[i].get("words") or {}).get("on_top")]


def _words(rows, recs):
	"""The words of a section: its main part's; a part may turn it into another one (word "turns": its name and place in the full name)."""
	words = recs[rows[0][0]].get("words") or {}
	turns = next(iter(_values(rows[1:], recs, "turns")), None)
	return {**words, "short": turns, "section": turns} if turns else words


def single_name(sections, recs):
	"""One seat and nothing beside it but its armrests is one product, not a run of sections: its own name from the feed (word "single"), else ""."""
	seats = [s for s in sections if not _words(s[0], recs).get("arm")]
	if len(seats) != 1 or seats[0][1] != 1 or any(qty != 1 for _rows, qty in sections):
		return ""
	return _filled(_words(seats[0][0], recs).get("single"), [*seats[0][0], *(row for rows, _qty in sections for row in rows if row not in seats[0][0])], recs)


def section_name(rows, recs):
	"""(name of a section with its size, sure)."""
	words, tops = _words(rows, recs), _tops(rows, recs)
	name = (words.get("section") or recs[rows[0][0]]["name"]) + (" with top unit" if tops else "")
	size = _size(words.get("w"), words.get("d"), _height(words, tops))
	return (f"{name}, {size}" if size else name), bool(words.get("section")) or len(rows) == 1


def _height(words, tops):
	return words["h"] + sum(t.get("h") or 0 for t in tops) if words.get("h") else 0


def _size(w, d, h):
	"""w = a number, or the widths of a run round a corner in words. What the brand does not print is left out."""
	if not w:
		return ""
	width = w if isinstance(w, str) else f"{w:g}W"
	return f"{width} x {d:g}D, {h:g}H" if d and h else f"{width} x {d:g}D" if d else width


def _in_order(sections, recs):
	"""The sections of the full name from left to right, without what is never named."""
	place = {"left": 0, "right": 2}
	return sorted((s for s in sections if not _words(s[0], recs).get("extra")), key=lambda s: place.get(_words(s[0], recs).get("end"), 1))


def _counted(shorts):
	"""[(short name, how many)] -> the words; the same one again beside it is counted: "2 x 90W"."""
	out = []
	for short, qty in shorts:
		if out and out[-1][0] == short:
			out[-1][1] += qty
		else:
			out.append([short, qty])
	return [f"{qty:g} x {short}" if qty > 1 else short for short, qty in out]


def _run_name(product, sections, recs):
	shown = _in_order(sections, recs)
	arms = [_words(rows, recs) for rows, _qty in shown if _words(rows, recs).get("arm")]
	seats = [s for s in shown if not _words(s[0], recs).get("arm")]
	floor = [s for s in seats if not _words(s[0], recs).get("on_top")]
	on_top = [s for s in seats if _words(s[0], recs).get("on_top")] if floor else []
	# top units: said of the whole only when every section has one, else of the section that has it
	inside = sum(qty for rows, qty in floor if _tops(rows, recs))
	count, tops = sum(qty for _rows, qty in floor), inside + sum(qty for _rows, qty in on_top)
	every = bool(tops) and tops >= count and (inside == count or not inside)

	def short_of(rows):
		return _words(rows, recs).get("short") or plain_variant(recs[rows[0][0]])

	named = _counted([(short_of(rows) + (" with top unit" if _tops(rows, recs) and not every else ""), qty) for rows, qty in floor or seats or shown])
	name = next((_words(rows, recs)["range"] for rows, _qty in shown if _words(rows, recs).get("range")), product)
	if named:
		name += f" ({' + '.join(named)})"
	tail = [f"top unit{'s' if tops > 1 else ''}"] if every else _counted([(short_of(rows), qty) for rows, qty in on_top])
	if arms and seats:
		sides = {a["arm"] for a in arms}
		tail += list(dict.fromkeys(a["arm_name"] for a in arms if a.get("arm_name"))) or ["armrests" if len(sides) > 1 else f"{arms[0]['arm']} armrest"]
	return name + (" with " + _joined(tail) if tail else "")


def _overall(sections, recs):
	"""The size of the whole: total width, largest depth and height; round a corner the widths one by one. "" when a part of it is not known."""
	shown = [(_words(rows, recs), _tops(rows, recs), qty) for rows, qty in _in_order(sections, recs)]
	arms = [(rows, qty) for rows, qty in sections if _words(rows, recs).get("arm") and _values(rows, recs, "aw")]
	shown = [x for x in shown if not (x[0].get("arm") and x[0].get("aw"))]
	floor = [x for x in shown if not x[0].get("on_top")]
	on_top = [w for w, _t, _q in shown if w.get("on_top")] if floor else []
	stands = floor or shown
	if not stands or any(not w.get("w") for w, _t, _q in stands) or any(w.get("wall") for w in on_top) or (len(stands) > 1 and any(w.get("alone") for w, _t, _q in stands)):
		return ""
	if any(w.get("corner") for w, _t, _q in stands):
		width = " + ".join(f"{'corner ' if w.get('corner') else ''}{w['w']:g}W" for w, _t, qty in stands for _n in range(int(qty)))
	else:
		width = sum(w["w"] * qty for w, _t, qty in stands) + sum(sum(_values(rows, recs, "aw")) * qty for rows, qty in arms)
	deep = max(w.get("whole_d") or w["d"] for w, _t, _q in stands) if all(w.get("d") for w, _t, _q in stands) else 0
	high = max(_height(w, t) for w, t, _q in stands) if all(w.get("h") for w, _t, _q in stands) and all(w.get("h") for w in on_top) else 0
	return _size(width, deep, high and high + max((w["h"] for w in on_top), default=0))


def configuration(product, sections, recs):
	"""(full name, small lines, sure) of a modular product. sections = [(rows, qty)]."""
	every, one = [row for rows, _qty in _in_order(sections, recs) for row in rows], single_name(sections, recs)
	colour = colours(every, recs) or (" + ".join(dict.fromkeys(_values(every, recs, "colour"))) if one else "")  # one product says both its colours
	sure = all(w.get("short") or w.get("extra") for w in (_words(rows, recs) for rows, _qty in sections))
	return one or _run_name(product, sections, recs), [x for x in (colour, _overall(sections, recs)) if x], sure