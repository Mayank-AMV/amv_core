"""What may be put together on a quotation, and how the whole is called. No database, no Frappe - so it can be tested anywhere.

Owner's rules (Lantav 15.6 Integrations Rule Book C8 b, 22-28 Dec 2026):
- every part is an item of its own; the full product, a configuration and its sections exist only on the quotation;
- a compulsory part cannot be left out, and only what fits is offered;
- one number, one full name, the parts under it; a modular product has sections, each with its parts.

A product (rec) is a dict: id, name, product, variant, colour, kind, size, needs, goes_with, optional, accessory_for, quote_name, words, note.
Which parts fit is data from the feed, never written here: "A / B" = choose one, "+" = the next choice, "B & C" = B and with it C."""

import re

from amv_core.amv_products.configuration import BLOCKED, PART, choices_of, linked_ids, split_links

MODULAR = "Modular"
MAIN, CHOSEN, ACCESSORY = "Main", "Part", "Accessory"


class NotPossible(ValueError):
	"""The choice cannot be quoted; the message says why, in plain words."""


def is_part(rec):
	return (rec.get("variant") or "").startswith(PART)


def is_accessory(rec):
	return bool(rec.get("accessory_for"))


def system_of(rec):
	"""What a modular product belongs to: its range, when the list of ranges marks that range Modular (owner 1 Jan 2027: "we can define the moduler
	ranges in ranges themselves"); in any other range only the sections of one product join. The mark comes with the words of the feed."""
	marked = rec["kind"] == MODULAR and (rec.get("words") or {}).get("modular_range")
	return (marked and rec.get("brand_range")) or rec["product"]


def called(rec):
	"""What the whole is called, when the words of its sections do not say it: the feed's word for it (Kreation X3 for its dresser), else the product."""
	return (rec.get("words") or {}).get("whole") or rec["product"]


def is_blocked(rec):
	"""The brand has to confirm it first: it may stand on a quotation, there without its price, never on an order (amv_products/order_stop.py)."""
	return BLOCKED in (rec.get("note") or "")


def is_loose(rec):
	"""A part that nothing starts with: a gas lift, a set of doors, and one the feed marks as standing only inside another (word "inside"), also when it
	brings a part of its own. An accessory may also be sold alone."""
	inside = (rec.get("words") or {}).get("inside")
	return is_part(rec) and not is_accessory(rec) and bool(inside or not (rec.get("needs") or rec.get("goes_with")))


def plain_variant(rec):
	return (rec.get("variant") or "").removeprefix(PART)


def part_word(rec):
	"""Only the part: "Slimline 2 Door wardrobe, set of doors" -> "Set of doors" (the feed says first what it belongs to, then the part)."""
	said = plain_variant(rec)
	whole, _comma, part = said.partition(", ")
	known = f"{rec.get('product') or ''} {rec.get('brand_range') or ''}".split()
	return part[:1].upper() + part[1:] if part and is_part(rec) and whole.split()[0] in known else said  # "Gas lift, 100 kg" names no product


def steps(rec, accessories=()):
	"""What is chosen after this product, in order: [{required, role, options, brings}]. accessories = the products that may name this one.
	brings = {option: [parts that come with it]}: a 198 high door on a 258 high body needs the 60 high door above it, on a 198 high body it does not."""
	said = lambda text, required: [{"required": required, "role": CHOSEN, "options": o, "brings": b} for o, b in choices_of(text)]
	out = said(rec.get("needs"), True)
	# a body needs its doors; a seat that is sold alone only MAY stand beside another one
	out += said(rec.get("goes_with"), is_part(rec))
	out += said(rec.get("optional"), False)
	by_variant = {}
	for a in accessories:
		if any(rec["id"] in choice for choice in split_links(a.get("accessory_for"))):
			by_variant.setdefault(plain_variant(a), []).append(a["id"])
	return out + [{"required": False, "role": ACCESSORY, "options": ids, "brings": {}} for ids in by_variant.values()]


def brought(step, option):
	"""The steps an option of this step brings with it. usual = the part the feed names beside it, in its own colour; the part another option brings to the
	same place may be taken instead: a Walnut door with an Alpine White one above it (owner 2 Jan 2027)."""
	every = step["brings"].values()
	return [{"required": True, "role": CHOSEN, "options": list(dict.fromkeys(more[n] for more in every if len(more) > n)), "brings": {}, "usual": usual}
	        for n, usual in enumerate(step["brings"].get(option, ()))]


def parts_of(step):
	"""Every part this step can bring in."""
	return [*step["options"], *(i for more in step["brings"].values() for i in more)]


def label(options):
	"""The heading of one choice: the feed's word for it ("step"), else what all options have in common."""
	said = {(o.get("words") or {}).get("step") for o in options}
	if len(said) == 1 and None not in said:
		return said.pop()
	names = list(dict.fromkeys(part_word(o) for o in options))
	if len(names) == 1:
		return names[0]
	common = names[0].split(" ")
	for name in names[1:]:
		words = name.split(" ")
		common = [w for w in common if w in words]
	said = " ".join(common).partition(",")[0].strip()
	return said if said[:1].isalpha() else "Choose one"  # only the same width is no heading


def _apart(rec, others):
	"""What the name of this part says and not all the others say: "198 cm high"."""
	said = [plain_variant(o).split(", ") for o in others]
	return ", ".join(w for w in plain_variant(rec).split(", ")[1:] if not all(w in s for s in said))


def option_text(option, options, brings=()):
	"""One option in its list: the colour when that is all that differs, else what it is (short, when the feed has a short name for all of them).
	brings = the parts that come with it: "Magnolia, 198 cm high + 60 cm high"."""
	words = option.get("words") or {}
	if all((o.get("words") or {}).get("step") and (o.get("words") or {}).get("part") for o in options):
		parts = {without_colour(o["words"]["part"], o.get("colour")) for o in options}
		text = option["colour"] if len(parts) == 1 and option.get("colour") else words["part"]
		return f"{text}, {words['turns']}" if words.get("turns") else text
	names = {plain_variant(o) for o in options}
	if len(names) == 1 and option.get("colour"):
		return option["colour"]
	if option.get("colour") and len({n.partition(", ")[0] for n in names}) == 1:  # the same doors in other heights, hung left or right
		return " + ".join(filter(None, (", ".join(filter(None, (option["colour"], _apart(option, options)))), *(_apart(b, [option]) for b in brings))))
	return option["name"]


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

	def follow(rec, more=()):
		for step in (*more, *steps(rec, accessories)):
			hit = next((i for i in left if i in step["options"]), None)
			if hit is None:
				if step["required"]:
					raise NotPossible(f"{rec['name']} needs one of: {label([recs[o] for o in step['options'] if o in recs] or [rec])}")
				continue
			left.remove(hit)
			(extras if step["role"] == ACCESSORY else out).append((hit, step["role"]))
			follow(recs[hit], brought(step, hit))

	follow(main)
	if left:
		raise NotPossible(f"{recs[left[0]]['name']} does not fit {main['name']}")
	return out + extras


# ---------- names and sizes ----------

def size_words(size):
	"""'288.6 x 224.6 x 135.8' -> '288.6W x 224.6D, 135.8H'; anything else stays as it is."""
	m = re.fullmatch(r"([\d.]+) x ([\d.]+) x ([\d.]+(?: ?- ?[\d.]+)?)", (size or "").strip())  # a chair's height may be a range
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
	"""The colour of the whole: only what is the same all over, else "" - then each row under the name shows its own. One body with doors in two colours
	names both, the lower door first."""
	doors, body, whole = (_one(_values(rows, recs, key)) for key in ("doors", "body", "colour"))
	if doors == "" and len(_values(rows, recs, "body")) == 1:
		doors = _joined(list(dict.fromkeys(_values(rows, recs, "doors"))))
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
		full = (text or "").format_map(_Open(words_of(rows, recs)))
		return re.sub(r"\bwith (\w+) (\w+) and \1 ", r"with \1 \2 and ", full)  # "with black shelf and black metal legs": one colour is said once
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
	if not main.get("quote_name") and any(role == CHOSEN and not (recs[i].get("words") or {}).get("with") for i, role in rows):
		return ""  # the names of the parts joined: each says its colour itself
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

def only_reference(rec):
	"""The picture is not exactly what the customer gets: the feed's note says so, its colour is still open, or the look follows from the parts chosen."""
	note = rec.get("note") or ""
	return "picture shows" in note or bool(re.search(r"colour( and \w+)? to be confirmed", note)) or bool((rec.get("words") or {}).get("look"))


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
#   noun = what joined seats are called, seats / count / back / armrest = what the parts say in that name, add = its word after the plus (sided = it
#   has a left or right side, front = it stands in front), l_name = the name of the L a corner makes, large = a long short side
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


def section_labels(recs):
	"""{id: (group, label)} for the list "Section": what may stand as a section, single pieces (panels, connectors), and the other parts as spare parts."""
	out = {}
	for i, rec in recs.items():
		words = rec.get("words") or {}
		group = "single" if words.get("extra") else "spare" if is_loose(rec) and not words.get("section") else "section"
		out[i] = (group, section_name([(i, MAIN)], recs)[0] if group != "spare" and words.get("section") else plain_variant(rec) or rec["name"])
	kinds = {}
	for i, (group, text) in out.items():
		kinds.setdefault((group, text), {}).setdefault(plain_variant(recs[i]), []).append(i)
	for (group, text), variants in kinds.items():
		if len(variants) > 1:  # a main and an add-on body of the same unit: the part tells them apart
			for ids in variants.values():
				for i in ids:
					part = without_colour((recs[i].get("words") or {}).get("part"), recs[i].get("colour"))
					out[i] = (group, f"{text} · {part[:1].lower() + part[1:]}" if part else plain_variant(recs[i]))
	return out


def section_name(rows, recs):
	"""(name of a section with its size, sure)."""
	words, tops = _words(rows, recs), _tops(rows, recs)
	own = words.get("section") or words.get("short") or recs[rows[0][0]]["name"]  # the name of the whole stands above: the short name is enough
	name = own[:1].upper() + own[1:] + (" with top unit" if tops else "")
	size = _size(words.get("w"), words.get("d"), _height(words, tops))
	return (f"{name}, {size}" if size else name), bool(words.get("section")) or len(rows) == 1


def own_colour(rows, recs, colour):
	"""The colour of a section of one row, when the colour line of the whole does not say it (a side panel, a table between two seats); else ""."""
	if len(rows) != 1:
		return ""
	rec = recs[rows[0][0]]
	words = rec.get("words") or {}
	word = next((words[k] for k in ("colour", "body", "doors") if words.get(k)), "")
	if not word:
		return "" if rec.get("colour") == colour else rec.get("colour") or ""
	return "" if {word, f"{word} body", f"{word} doors"} & set((colour or "").split(", ")) else word


def part_name(rec, section, recs, colour="", titled=False):
	"""The short name of a part in its row: without the colour of the whole, and without what the row of its section says already ("Armrest 1, pair")."""
	name = without_colour((rec.get("words") or {}).get("part"), colour)
	said = f"{_words(section, recs).get('arm_name')}, "
	rest = name.removeprefix(said) if titled else name
	what = lambda r: without_colour((r.get("words") or {}).get("part"), r.get("colour"))
	twins = [recs[i] for i, _role in section if i != rec["id"] and what(recs[i]) == what(rec)]
	apart = _apart(rec, twins) if twins and rest else ""  # two sets of doors one above the other: each says its height
	if apart:
		head, bracket, tail = rest.partition(" (")
		rest = f"{head}, {apart}{bracket}{tail}"
	return rest[:1].upper() + rest[1:]

def _height(words, tops):
	return words["h"] + sum(t.get("h") or 0 for t in tops) if words.get("h") else 0


def _size(w, d, h):
	"""w = a number, or the widths of a run round a corner in words. What the brand does not print is left out."""
	if not w:
		return ""
	width = w if isinstance(w, str) else f"{w:g}W"
	return f"{width} x {d:g}D, {h:g}H" if d and h else f"{width} x {d:g}D" if d else width


def _place(section, recs):
	"""0 = first in the run, 2 = last, 1 = between."""
	return {"left": 0, "right": 2}.get(_words(section[0], recs).get("end"), 1)


def _in_order(sections, recs):
	"""The sections of the full name from left to right, without what is never named."""
	return sorted((s for s in sections if not _words(s[0], recs).get("extra")), key=lambda s: _place(s, recs))


def _joined_seats(sections, recs):
	"""(seats, corner, added) of seats that make one piece of furniture (word "noun"); ([], None, []) for anything else."""
	body = [s for s in sections if not (_words(s[0], recs).get("arm") or _words(s[0], recs).get("extra"))]
	seats = [s for s in body if _words(s[0], recs).get("noun")]
	corners = [s for s in body if _words(s[0], recs).get("l_name")]
	added = [s for s in body if _words(s[0], recs).get("add")]
	if not seats or len(corners) > 1 or len(seats) + len(corners) + len(added) != len(body):
		return [], None, []
	if corners:  # the long side of an L leads: in its size, and in what is said to stand left or right
		seats.sort(key=lambda s: -sum(_values(s[0], recs, "count")[:1]))
	return seats, corners[0] if corners else None, added


def joined_name(sections, recs):
	"""Seats joined to one piece of furniture: the seat first, what stands beside it after a plus, back and armrest in brackets; "" for anything else."""
	seats, corner, added = _joined_seats(sections, recs)
	if not seats:
		return ""
	rows = [row for section, _qty in sections for row in section]
	if corner:
		count = sum(sum(_values(s, recs, "count")[:1]) * qty for s, qty in seats)
		large = "large " if any(_values(s, recs, "large") for s, _qty in seats) else ""
		name = _words(corner[0], recs)["l_name"].format(count=f"{count:g}", large=large)
	else:
		name = " + ".join(_counted([(next(iter(_values(s, recs, "seats")), _words(s, recs).get("short")), qty) for s, qty in seats])) + " " + _words(seats[0][0], recs)["noun"]
	name += "".join(f" + {x}" for x in _counted([(_words(s, recs)["add"], qty) for s, qty in added]))
	backs = list(dict.fromkeys(b for s, _qty in [*seats, *added] for b in _values(s, recs, "back")))  # a corner has only the plain one and does not count
	inside = [*(backs if len(backs) == 1 else []), *dict.fromkeys(_values(rows, recs, "armrest"))]
	return f"{name} ({' with '.join(inside)})" if inside else name


def side_of(sections, recs):
	"""What has to be told left or right: the piece added at one end, or the first seat of an L; "" when both sides are alike."""
	seats, corner, added = _joined_seats(sections, recs)
	if corner:
		names = [_words(s, recs).get("short") for s, _qty in seats]
		return names[0] if len(set(names)) > 1 else ""
	return next((_words(s, recs)["add"] for s, _qty in added if _words(s, recs).get("sided")), "") if seats else ""


def in_row_order(sections, recs, side=""):
	"""The rows as the furniture stands, from left to right; armrests, then connectors, panels and fillers last."""
	rank = lambda s: 2 if _words(s[0], recs).get("extra") else 1 if _words(s[0], recs).get("arm") else 0
	body, rest = [s for s in sections if not rank(s)], sorted((s for s in sections if rank(s)), key=rank)
	seats, corner, _added = _joined_seats(sections, recs)
	if corner:
		body = [seats[0], corner, *seats[1:]]
		body = body[::-1] if side == "right" else body
	elif seats:
		body.sort(key=lambda s: (-1 if side == "left" else 1) if _words(s[0], recs).get("sided") else 0)
	else:
		body.sort(key=lambda s: _place(s, recs))
	return [*body, *rest]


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
	# top units inside a section: said of the whole only when every section has one, else of the section that has it. Different top units
	# that are sections of their own are only called "top units": their rows say which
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
	tail = ["top units"] if len(tail) > 1 else tail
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
	wide = sum(sum(_values(rows, recs, "aw")) * qty for rows, qty in arms)
	seats, corner, _added = _joined_seats(sections, recs)
	if corner:  # an L: its two sides, each with the corner and one armrest
		ends, high = [_words(s, recs) for s, qty in seats for _n in range(int(qty))], [_words(s, recs).get("h") for s, _qty in seats]
		return _size(*(e["w"] + _words(corner[0], recs)["w"] + wide / 2 for e in ends), max(high)) if len(ends) == 2 and all(high) else ""
	front = max((w["d"] for w, _t, _q in stands if w.get("front") and w.get("d")), default=0) if any(not w.get("front") for w, _t, _q in stands) else 0
	stands = [x for x in stands if not (front and x[0].get("front"))]
	if any(w.get("corner") for w, _t, _q in stands):
		width = " + ".join(f"{'corner ' if w.get('corner') else ''}{w['w']:g}W" for w, _t, qty in stands for _n in range(int(qty)))
	else:
		width = sum(w["w"] * qty for w, _t, qty in stands) + wide
	deep = front + max(w.get("whole_d") or w["d"] for w, _t, _q in stands) if all(w.get("d") for w, _t, _q in stands) else 0
	high = max(_height(w, t) for w, t, _q in stands) if all(w.get("h") for w, _t, _q in stands) and all(w.get("h") for w in on_top) else 0
	return _size(width, deep, high and high + max((w["h"] for w in on_top), default=0))


def one_system(recs):
	"""The one range these modular pieces belong to; refuses pieces of two."""
	found = list(dict.fromkeys(system_of(r) for r in recs))
	if len(found) > 1:
		raise NotPossible(f"{found[1]} does not join {found[0]}")
	return found[0]


def configuration(product, sections, recs, side=""):
	"""(full name, small lines, sure) of a modular product. sections = [(rows, qty)]; side = left / right, where side_of names something."""
	every, one = [row for rows, _qty in _in_order(sections, recs) for row in rows], single_name(sections, recs)
	what = side_of(sections, recs)
	where = f"{what[:1].upper()}{what[1:]}{f' on the {side}' if side else ': left or right to be confirmed'}" if what else ""
	colour = colours(every, recs) or (" + ".join(dict.fromkeys(_values(every, recs, "colour"))) if one else "")  # one product says both its colours
	sure = all(w.get("short") or w.get("extra") for w in (_words(rows, recs) for rows, _qty in sections))
	return one or joined_name(sections, recs) or _run_name(product, sections, recs), [x for x in (colour, _overall(sections, recs), where) if x], sure