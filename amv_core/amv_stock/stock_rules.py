"""What the billed codes become in our stock: which parts make a product, what it is called, and what we hold where. No database, no Frappe.

Owner's rules (Lantav 4 Procurement Rule Book C4, C5, 1 Jan 2027):
- ERPNext counts and costs every code in every place; a product made of several codes is only held together here, so its parts can be changed or taken apart;
- New arrivals offers what fits, a person decides; Inventory shows what we can sell, under the name of the quotation;
- a location is an address (Karnal 118/4); what goods lie there for is its use: New arrivals, Warehouse, Display, Display sample, R&D sample.

A place is written "location · use", and only by its use while the company has one location.

"made" says what one piece is: {"modular": 0, "sections": [[main, part, ...]]} with the IDs of AMV Products; an item that is sold as it is has one ID.
A fixed product is one code, a product with parts holds its codes. Of a modular range we hold the sections, each with its codes: how they stand together
is decided on the quotation. An accessory keeps its own line until it is fitted to a product or section; then it is one of its parts and can be taken
off again. Any part can be kept as a single part. Which parts and accessories fit is data from the feed, never written here."""

import hashlib
import json
from collections import Counter

from amv_core.amv_products.rules import parts_inside, pieces_in
from amv_core.amv_selling import parts_rules as parts

WAITING, SENT_BACK, APPROVED = "Waiting for approval", "Sent back", "Approved"
NEW_ARRIVALS, WAREHOUSE, DISPLAY = "New arrivals", "Warehouse", "Display"
SAMPLES = ("Display sample", "R&D sample")
FOR_SALE = (WAREHOUSE, DISPLAY)
PLACES = (*FOR_SALE, *SAMPLES)
USES = (NEW_ARRIVALS, *PLACES)
ARRIVAL, MOVE, CHANGED, MADE, OFF, SOLD = "Arrivals", "Move", "Change parts", "Make complete", "Take off the list", "Delivered"
NO_GOODS_MOVE = (CHANGED, OFF, SOLD)  # only what we hold together changes; ERPNext's count stays as it is
SET, SEP = "set-", " · "


def use_of(place):
	return (place or "").rpartition(SEP)[2]


def location_of(place):
	return (place or "").rpartition(SEP)[0]


class StockError(ValueError):
	"""What is asked cannot be done; the message says why, in plain words."""


# ---------- one product ----------

def single(i):
	return {"modular": 0, "sections": [[i]]}


def pieces_of(made):
	return Counter(i for section in made["sections"] for i in section)


def is_single(made):
	return sum(pieces_of(made).values()) == 1


def key_of(made):
	"""The same product with the same parts always has the same key, whoever made it and when."""
	if is_single(made):
		return made["sections"][0][0]
	same = json.dumps([int(bool(made["modular"])), sorted([s[0], *sorted(s[1:])] for s in made["sections"])])
	return SET + hashlib.sha256(same.encode()).hexdigest()[:20]


def read_made(value, recs):
	"""What a page or the AI sent, checked: known products, and parts that go together."""
	sections = (value or {}).get("sections") if isinstance(value, dict) else None
	if not isinstance(sections, list) or not sections or not all(isinstance(s, list) and s and all(isinstance(i, str) for i in s) for s in sections):
		raise StockError("No product selected.")
	made = {"modular": int(bool(value.get("modular"))), "sections": sections}
	unknown = [i for i in pieces_of(made) if i not in recs]
	if unknown:
		raise StockError(f"{unknown[0]} is not in AMV Products.")
	if made["modular"]:
		if len({parts.system_of(recs[i]) for i in pieces_of(made)}) > 1 or any(recs[i]["kind"] != parts.MODULAR for i in pieces_of(made)):
			raise StockError("Only sections of one modular range can be put together.")
	if len(sections) > 1:
		raise StockError("A modular product is kept by its sections; how they stand together is decided on the quotation.")
	describe(made, recs)
	return made


def _rows(ids, recs, modular):
	"""([(id, role)], does every part fit by the product records)"""
	if len(ids) == 1:
		return [(ids[0], parts.MAIN)], True
	try:
		return parts.arrange(ids, recs, [recs[i] for i in ids if parts.is_accessory(recs[i])], alone=modular), True
	except parts.NotPossible as e:
		if not modular:
			raise StockError(str(e)) from e
		return [(ids[0], parts.MAIN), *((i, parts.CHOSEN) for i in ids[1:])], False


def describe(made, recs, whole=False):
	"""{name, colour, sure}: the name of the quotation. sure = every part fits by the product records, and the name is known.
	whole = also a single section is called after the whole: "Kalista wardrobe (3-door)"."""
	first = recs[made["sections"][0][0]]
	if not whole and is_single(made) and (parts.is_part(first) or first["kind"] == parts.MODULAR):  # a part kept as a part is called what it is
		return {"name": parts.without_colour(first["name"], first["colour"]), "colour": first["colour"] or "", "sure": True}
	if not made["modular"]:
		rows, _fits = _rows(made["sections"][0], recs, False)
		name, sure = parts.set_name(rows, recs)
		return {"name": name, "colour": parts.set_look(rows, recs) or (first["colour"] or "" if len(rows) == 1 else ""), "sure": sure}
	placed, fit = {}, True
	for ids in made["sections"]:
		rows, fits = _rows(ids, recs, True)
		same = tuple(sorted(i for i, _role in rows))
		placed[same] = (rows, placed.get(same, (rows, 0))[1] + 1)
		fit = fit and fits
	placed = parts.in_row_order(list(placed.values()), recs)
	name, _info, sure = parts.configuration(parts.called(first), placed, recs)
	return {"name": name, "colour": _all_colours([row for rows, _qty in placed for row in rows], recs), "sure": sure and fit}


def _all_colours(rows, recs):
	"""The colour of the whole; where sections differ, all of them: "Grey Oak + Magnolia doors, Alpine White body"."""
	same = parts.colours(rows, recs)
	if same:
		return same
	said = {key: list(dict.fromkeys((recs[i].get("words") or {}).get(key) for i, _role in rows if (recs[i].get("words") or {}).get(key))) for key in ("doors", "body", "colour")}
	return ", ".join(" + ".join(said[key]) + word for key, word in (("doors", " doors"), ("body", " body")) if said[key]) or " + ".join(said["colour"])


def _word(rec, key):
	return (rec.get("words") or {}).get(key) or ""


def about_section(made, recs):
	"""{section, full, section_type, unit} in the words of AMV Products: its name under its range, its full name, its own category, and is it a main unit (stands
	alone) or an add-on."""
	first = recs[made["sections"][0][0]]
	name = section_of(made, recs)
	return {"section": name, "full": _full_name(first, name), "section_type": _word(first, "category"), "unit": _word(first, "unit")}


def _full_name(rec, section):
	"""A section by its full name: "Upmods sofa, 2 seater XL"; where the section says the last word of its range itself, that word is said once:
	"Kreation X3 Dresser" and "Dresser 1" = "Kreation X3 Dresser 1"."""
	before, _space, last = (rec["product"] or "").rpartition(" ")
	if before and last.lower() == section.split(",")[0].split(" ")[0].lower():
		return f"{before} {section}"
	own, _comma, last = _called_alone(rec)["name"].rpartition(", ")  # a connector: its own name says both, "Upmods sofa, connector"
	whole = _word(rec, "range") or (own if last.lower() == section.lower() else "") or parts.called(rec)
	return f"{whole}, {section[:1].lower() if section[1:2].islower() else section[:1]}{section[1:]}" if whole else section


def _in_range(rec, about):
	"""The order under a range: the category of the product first, parts and accessories last; main units before add-ons."""
	kind = about["section_type"]
	return (not kind, kind != rec.get("category"), kind, about["unit"] == "Add-on", about["section"])


def section_of(made, recs):
	"""The name of a section under its range, as in the rows of the quotation."""
	return parts.section_name(_rows(made["sections"][0], recs, True)[0], recs)[0]


# ---------- the codes inside one code ----------

def share(amount, weights):
	"""One amount over several parts by their list price, to the paisa; the largest part takes the rounding. None while a list price is missing."""
	if not weights or not all(x and x > 0 for x in weights):
		return None
	out, big = [round(amount * x / sum(weights), 2) for x in weights], weights.index(max(weights))
	out[big] = round(out[big] + round(amount, 2) - sum(out), 2)
	return out


def inside(i, recs, cpl=None, cost=None, gst=None):
	"""What stands inside one code: {pieces: [{code, name} of its packages], holds: [{code, name, colour, qty, cost, gst}]}. ERPNext counts and costs the code
	itself; cost and gst of its parts are their share of it by list price, None where that is not known. The pieces have no price: never a cost."""
	held = [(x, q) for x, q in parts_inside(recs[i]).items() if x in recs]
	weights = [((cpl or {}).get(x) or 0) * q for x, q in held]
	costs, gsts = (share(v, weights) if v is not None and len(held) == len(parts_inside(recs[i])) else None for v in (cost, gst))
	return {"pieces": pieces_in(recs[i].get("piece_codes")),
	        "holds": [{"code": recs[x]["item"], **_called_alone(recs[x]), "qty": q, "cost": costs and costs[n], "gst": gsts and gsts[n]} for n, (x, q) in enumerate(held)]}


# ---------- parts and accessories ----------

def made_from(ids, recs):
	"""One piece of these parts, the main one first."""
	return {"modular": int(len(ids) > 1 and recs[ids[0]]["kind"] == parts.MODULAR), "sections": [list(ids)]}


def _called_alone(rec):
	return {"name": parts.without_colour(rec["name"], rec["colour"]), "colour": rec["colour"] or ""}


def _own_section(rec):
	"""A connector or a panel: nothing starts with it, yet it stands as a section of its own."""
	return bool((rec.get("words") or {}).get("section"))


def _steps(rec, near):
	"""The choices inside one product or section; what may stand beside it is chosen on the quotation."""
	beside = [] if parts.is_part(rec) else parts.split_links(rec.get("goes_with"))
	return [s for s in parts.steps(rec, near) if s["required"] or s["options"] not in beside]


def _step_label(step, recs, near):
	"""The word for one part. When all its options have in common is the name of the range, it says nothing: then the options are named."""
	options, rec = [recs[o] for o in step["options"] if o in recs] or [recs[near]], recs[near]
	said = parts.label(options)
	if said != "Choose one" and set(said.split()) - set(f"{rec.get('product') or ''} {rec.get('brand_range') or ''}".split()):
		return said
	names = list(dict.fromkeys(parts.part_word(o).partition(",")[0].removeprefix(said).strip() for o in options))
	return " / ".join(names[:4]) + (" …" if len(names) > 4 else "")


def _main_label(rec):
	return (rec.get("words") or {}).get("step") or "Main part"


def _optional(rec):
	return parts.split_links(rec.get("optional"))


def _required(rec):
	return {o for s in parts.steps(rec) if s["required"] for o in parts.parts_of(s)}


def is_extra(i, recs):
	"""An accessory: the feed names it as one, or only as a part that may be added."""
	return parts.is_accessory(recs[i]) or (any(i in o for r in recs.values() for o in _optional(r)) and not any(i in _required(r) for r in recs.values()))


def extras_in(made, recs):
	"""The accessories fitted to it."""
	ids = made["sections"][0]
	must = {o for i in ids for o in _required(recs[i])}
	return [i for i in ids[1:] if parts.is_accessory(recs[i]) or (i not in must and any(i in o for x in ids for o in _optional(recs[x])))]


def without(made, gone):
	ids = list(made["sections"][0])
	for i in gone:
		ids.remove(i)
	return {"modular": int(bool(made["modular"]) and len(ids) > 1), "sections": [ids]}


def fits_names(i, recs):
	"""The products this accessory is for, by name."""
	named = {o for options in parts.split_links(recs[i].get("accessory_for")) for o in options}
	return sorted({r["product"] or r["name"] for r in recs.values() if r["id"] in named or any(i in o for o in _optional(r))})


def is_part(made, recs):
	"""A part that stands alone: it is not complete without others, or only belongs to others."""
	first = recs[made["sections"][0][0]]
	return is_single(made) and (is_extra(first["id"], recs) or (parts.is_part(first) and not (parts.is_loose(first) and _own_section(first))))


# ---------- New arrivals: what fits together ----------

class _Arrivals:
	def __init__(self, free, recs, lots, prefer):
		self.free = Counter({i: int(n) for i, n in free.items() if n > 0})
		self.left = Counter(self.free)
		self.recs, self.prefer = recs, prefer or {}
		self.lots = {i: [dict(x) for x in rows] for i, rows in lots.items()}
		self.orders = {i: {x.get("order") for x in rows} - {None, ""} for i, rows in lots.items()}
		self.whole, self.lacking, self.single = [], [], []  # complete products and sections; those that miss a part; parts nothing takes

	def _best(self, step, near, main, left):
		"""Of the parts that are here: the one the person chose, one whose own second part is here too, the same colour, the same order."""
		wanted, rec = self.prefer.get(main) or [], self.recs[near]
		here = [o for o in step["options"] if left[o] > 0 and o in self.recs]
		return sorted(here, key=lambda o: (o not in wanted, any(left[i] <= 0 for i in step["brings"].get(o, ())), (self.recs[o]["colour"] or "") != (rec["colour"] or ""),
		                                   not (self.orders.get(o, set()) & self.orders.get(near, set())), o))

	def _complete(self, main, left):
		"""One piece with the parts it must have -> (IDs, what is missing, {part: all here that fit in its place})"""
		left = Counter(left)
		left[main] -= 1
		ids, missing, choices = [main], [], {}

		def follow(i, more=()):
			for step in (*more, *parts.steps(self.recs[i])):
				if not step["required"]:
					continue
				here = self._best(step, i, main, left)
				if not here:
					missing.append(_step_label(step, self.recs, i))
					continue
				if len(here) > 1:
					choices[here[0]] = here
				left[here[0]] -= 1
				ids.append(here[0])
				follow(here[0], parts.brought(step, here[0]))

		follow(main)
		return ids, missing, choices

	def _take(self, ids, n):
		"""n pieces of these parts leave what is free -> {id: its bills}, the oldest goods first."""
		bills = {}
		for i, each in Counter(ids).items():
			self.left[i] -= each * n
			todo, rows = each * n, self.lots.get(i, [])
			bills[i] = []
			while todo > 0 and rows:
				used = min(todo, rows[0]["qty"])
				bills[i].append(rows[0]["bill"])
				rows[0]["qty"] -= used
				todo -= used
				if rows[0]["qty"] <= 0:
					rows.pop(0)
		return bills

	def _keep(self, where, ids, n, **more):
		where.append({"ids": ids, "n": n, "missing": [], "choices": {}, "check": [], **more, "bills": self._take(ids, n)})

	def products(self):
		"""Products of their own with their parts: a body with its doors, a backrest with its seat and legs."""
		mains = [i for i in self.left if self.recs[i]["kind"] != parts.MODULAR and not parts.is_loose(self.recs[i]) and not parts.is_accessory(self.recs[i]) and _required(self.recs[i])]
		inside = {o for i in mains for s in parts.steps(self.recs[i]) for o in parts.parts_of(s)}
		for main in sorted(mains, key=lambda i: (i in inside, i)):  # a headboard takes the bed base before the base stands alone
			while self.left[main] > 0:
				ids, missing, choices = self._complete(main, self.left)
				n = min(self.left[i] // q for i, q in Counter(ids).items())
				self._keep(self.lacking if missing else self.whole, ids, n, missing=missing, choices=choices)

	def modular(self):
		"""The sections of the modular ranges, each with its parts. Parts that no section takes by the records are shown with the section that still lacks
		some, for a person to check."""
		for system in sorted({parts.system_of(self.recs[i]) for i in self.left if self.left[i] > 0 and self.recs[i]["kind"] == parts.MODULAR}):
			mine = [i for i in sorted(self.left) if self.left[i] > 0 and self.recs[i]["kind"] == parts.MODULAR and parts.system_of(self.recs[i]) == system]
			left, found = Counter(self.left), []
			for main in (i for i in mine if not parts.is_loose(self.recs[i])):
				while left[main] > 0:
					ids, missing, choices = self._complete(main, left)
					found.append({"ids": ids, "missing": missing, "choices": choices, "check": []})
					left -= Counter(ids)
			rest = [i for i in mine if parts.is_loose(self.recs[i]) and not is_extra(i, self.recs) for _n in range(left[i])]
			found += [{"ids": [i], "missing": [], "choices": {}, "check": []} for i in rest if _own_section(self.recs[i])]
			rest = [i for i in rest if not _own_section(self.recs[i])]
			lacks = next((x for x in found if x["missing"]), None)
			if lacks and rest:
				lacks.update({"ids": [*lacks["ids"], *rest], "missing": [], "check": list(dict.fromkeys(self.recs[i]["name"] for i in rest))})
			same = {}
			for x in found:
				same.setdefault(tuple(x["ids"]), [x, 0])[1] += 1
			for x, n in same.values():
				self._keep(self.lacking if x["missing"] else self.whole, **x, n=n)

	def others(self):
		"""What is left: complete goods and accessories, each a line of its own, and parts whose product is not here."""
		for i, n in sorted(self.left.items()):
			if n > 0:
				loose = parts.is_loose(self.recs[i]) and not is_extra(i, self.recs) and any(i in parts.parts_of(s) for r in self.recs.values() if r["id"] != i for s in parts.steps(r))
				self._keep(self.single if loose else self.whole, [i], n)

	def _groups(self):
		"""Which of these stand in one line: a modular range; products that compete for the same parts, as long as a part is missing or left over;
		everything else by itself."""
		every = [*self.whole, *self.lacking, *self.single]
		group = {id(x): id(x) for x in every}

		def join(mine):
			for x in mine:
				group[id(x)] = id(mine[0])

		systems, others = {}, []
		for x in every:
			rec = self.recs[x["ids"][0]]
			if is_extra(rec["id"], self.recs):
				continue
			if rec["kind"] == parts.MODULAR:
				systems.setdefault(parts.system_of(rec), []).append(x)
			else:
				others.append(x)
		for mine in systems.values():
			join(mine)
		open_ids, todo = {i for x in (*self.lacking, *self.single) if x in others for i in x["ids"]}, list(others)
		while todo:
			mine, ids, grew = [todo.pop(0)], set(), True
			while grew:
				ids = {i for x in mine for i in x["ids"]}
				takes = ids | {o for i in ids for o in _required(self.recs[i])}
				more = [x for x in todo if takes & set(x["ids"]) or any(ids & _required(self.recs[i]) for i in x["ids"])]
				todo, grew = [x for x in todo if x not in more], bool(more)
				mine += more
			if ids & open_ids:
				join(mine)
		out = {}
		for x in every:
			out.setdefault(group[id(x)], []).append(x)
		return list(out.values())

	def _line(self, mine):
		whole, loose, used, lacks, bills = [x for x in mine if x in self.whole], Counter(), Counter(), {}, {}
		for x in mine:
			for i, found in x["bills"].items():
				bills.setdefault(i, []).extend(found)
			(used if x in whole else loose).update({i: q * x["n"] for i, q in Counter(x["ids"]).items()})
			if x["missing"]:
				lacks[x["ids"][0]] = {"of": len(x["ids"]) + len(x["missing"]), "missing": x["missing"]}
		have = loose + used
		for main in lacks:  # the parts it lacks went to another product: a person may give them to this one instead
			ids, missing, choices = self._complete(main, have)
			if not missing and not any(x["ids"] == ids for x in whole):
				whole.append({"ids": ids, "n": 0, "choices": choices, "check": []})
		modular = self.recs[mine[0]["ids"][0]]["kind"] == parts.MODULAR and not is_extra(mine[0]["ids"][0], self.recs)
		makes = []
		for x in whole:
			made = made_from(x["ids"], self.recs)
			makes.append({"key": key_of(made), "made": made, **describe(made, self.recs), **(about_section(made, self.recs) if modular else {}), "pieces": x["n"], "needs": dict(pieces_of(made)), "check": x["check"],
			              "choices": {i: [{"id": o, **_called_alone(self.recs[o])} for o in found] for i, found in x["choices"].items()}})
		if modular:
			makes.sort(key=lambda m: _in_range(self.recs[m["made"]["sections"][0][0]], m))
		first = self.recs[(makes[0]["made"]["sections"][0] if makes else mine[0]["ids"])[0]]
		rows = [{"id": i, "code": self.recs[i]["item"], **_called_alone(self.recs[i]), "have": n, "left": loose[i], **inside(i, self.recs), "bills": list(dict.fromkeys(bills.get(i, []))), **lacks.get(i, {})} for i, n in have.items()]
		said = self._title(makes, rows, first, modular)
		of = lambda i: self.recs[i].get("category") or ""
		kinds = {of(m["made"]["sections"][0][0]) for m in makes} or {of(first["id"])}  # a range may hold dressers and wardrobes
		split = Counter()  # its pieces in each of them, for the filter of the page
		for m in makes:
			split[of(m["made"]["sections"][0][0])] += sum(m["needs"].values()) * m["pieces"]
		for i, n in loose.items():
			split[of(i)] += n
		return {"key": makes[0]["key"] if len(makes) == 1 and not modular and not loose else f"{first['id']} +", **said, **{k: first.get(k) or "" for k in ("brand", "division", "brand_range")}, "category": kinds.pop() if len(kinds) == 1 else "",
		        "categories": {k: n for k, n in sorted(split.items()) if k and n} if len(kinds) > 1 else {},
		        "bills": sorted({b for r in rows for b in r["bills"]}), "modular": int(modular), "whole": int(not loose), "makes": makes, "parts": rows,
		        "pieces": sum(m["pieces"] for m in makes) + sum(loose.values()), "fits": fits_names(first["id"], self.recs) if is_extra(first["id"], self.recs) else []}

	def _title(self, makes, rows, first, modular):
		if modular:
			return {"name": parts.called(first), "colour": ""}  # as in the product list of Selling
		if len(makes) == 1:
			return {k: makes[0][k] for k in ("name", "colour")}
		mains = [self.recs[m["made"]["sections"][0][0]] for m in makes] or [self.recs[r["id"]] for r in rows if "of" in r]
		if not makes and len(rows) == 1 or len(mains) == 1:
			return _called_alone(mains[0] if mains else first)
		for key in ("product", "brand_range", "type"):  # several products that share parts: what they have in common
			said = {r.get(key) or "" for r in mains or [first]}
			if len(said) == 1 and "" not in said:
				return {"name": said.pop(), "colour": ""}
		return {"name": first.get("category") or first["name"], "colour": ""}


def suggest(free, recs, lots=None, prefer=None):
	"""Everything in New arrivals, each piece once. free = {id: pieces}; recs = these products and all they are linked with; lots = {id: [{bill, order, qty}]}, the
	oldest first; prefer = {main part: [parts the person chose for it]}. A line: makes = what can be made complete and how many of each are proposed (0 = its
	parts went to another one of the line), parts = every part with have (pieces) and left (pieces no proposed product uses). Complete lines come first."""
	a = _Arrivals(free, recs, lots or {}, prefer)
	a.products()
	a.modular()
	a.others()
	return sorted((a._line(mine) for mine in a._groups()), key=lambda x: (not x["whole"], x["name"], x["colour"]))


# ---------- Inventory: the parts of a product are chosen anew ----------

def slots(ids, free, recs):
	"""What is chosen for this product, in order: [{label, required, chosen, options: [{id, name, colour, here}]}]. free = {id: pieces in the same place that may be used, its own included}.
	Only what fits and is there is offered; an optional part that is not there is not mentioned. check = a part that does not belong by the records."""
	near, left, out, seen = [r for r in recs.values() if parts.is_accessory(r)], list(ids[1:]), [], set()
	free = Counter(free)
	free.subtract(ids)
	option = lambda i: {"id": i, **_called_alone(recs[i]), "here": max(int(free[i]), 0)}

	def follow(rec, more=()):
		for step in (*more, *_steps(rec, near)):
			options = [o for o in step["options"] if o in recs and (step["required"] or o not in seen)]
			seen.update(options)
			hit = next((i for i in left if i in options), "")
			here = [o for o in options if o == hit or free[o] > 0]
			if hit:
				left.remove(hit)
			if here or step["required"]:
				out.append({"label": _step_label(step, recs, rec["id"]), "required": int(step["required"]), "chosen": hit, "options": [option(o) for o in here]})
			if hit:
				follow(recs[hit], parts.brought(step, hit))

	follow(recs[ids[0]])
	return out + [{"label": "Please check", "required": 0, "chosen": i, "options": [option(i)], "check": 1} for i in left]


def choose_parts(made, ids, free, recs):
	"""Inventory, button Change. ids = what the person has chosen so far, the main part first (None = as it is now).
	{main, slots, missing, ids, made, name, colour}: made = what it becomes; while a compulsory part is missing the parts stay single parts."""
	now = made["sections"][0]
	ids, free = list(ids or now), Counter(free) + Counter(now if len(now) > 1 else [])  # what it holds now may be chosen again
	if any(i not in recs for i in ids):
		raise StockError("A part is not in AMV Products.")
	odd = {s["chosen"] for s in slots(now, {}, recs) if s.get("check")}
	found = [s for s in slots(ids, free, recs) if not s.get("check") or s["chosen"] in odd]  # what the new choice has no place for stays behind
	ids = [ids[0], *(s["chosen"] for s in found if s["chosen"])]
	missing = _missing(found)
	new = single(ids[0]) if missing else made_from(ids, recs)
	mains = [i for i in dict.fromkeys((ids[0], now[0], *sorted(free))) if i in recs and (i in (ids[0], now[0]) or (free[i] > 0 and len(now) > 1 and _takes(i, ids, recs)))]
	return {"main": {"label": _main_label(recs[ids[0]]), "chosen": ids[0], "options": [{"id": i, **_called_alone(recs[i]), "here": max(int(free[i]) - (i == ids[0]), 0)} for i in mains]},
	        "slots": found, "missing": missing, "ids": ids, "made": new, "same": int(key_of(new) == key_of(made)), **{k: v for k, v in describe(new, recs).items() if k != "sure"}}


def _missing(found):
	"""The compulsory parts that are not chosen. A part outside the records may stand for one of them: then a person checks it, nothing is called missing."""
	return [] if any(s.get("check") for s in found) else [s["label"] for s in found if s["required"] and not s["chosen"]]


# ---------- Inventory, button Move: everything that belongs to it, as it is now and as it should be ----------

MOST = 60  # so many products at most are offered for one main part


def _reach(main, recs, near):
	"""Every part that can stand in a product that starts with this one."""
	seen, todo = set(), [main]
	while todo:
		for step in _steps(recs[todo.pop()], near):
			more = {i for i in parts.parts_of(step) if i in recs} - seen
			seen |= more
			todo += more
	return seen


def is_whole(made, recs):
	"""Nothing it must have is missing, and every part belongs to it by the product records."""
	ids = made["sections"][0]
	return _rows(ids, recs, True)[1] and not _missing(slots(ids, {}, recs))


def _starts_nothing(rec):
	"""A part that only stands inside another product, also when it brings a part of its own: the bar of a dining table with its tray."""
	return parts.is_loose(rec) and rec["kind"] != parts.MODULAR


def makeable(main, pool, recs):
	"""[made]: every complete product that starts with this part and can be made from these pieces. pool = {id: pieces}."""
	found = {}
	if _starts_nothing(recs[main]):
		return []

	def grow(ids, skipped):
		if len(found) >= MOST:
			return
		chosen = slots(ids, pool, recs)
		word = lambda s: (s["label"], frozenset(o["id"] for o in s["options"]))
		step = next((s for s in chosen if not s["chosen"] and s["options"] and word(s) not in skipped), None)
		if not step:
			made = made_from(ids, recs)
			if not _missing(chosen) and is_whole(made, recs):
				found.setdefault(key_of(made), made)
			return
		if not step["required"]:
			grow(ids, {*skipped, word(step)})
		for o in step["options"]:
			grow([*ids, o["id"]], skipped)

	grow([main], frozenset())
	return list(found.values())


def _word_of(rec):
	"""A part inside its product: "Backrest", and its colour."""
	return {"word": parts.without_colour(parts.part_word(rec), rec["colour"]), "colour": rec["colour"] or ""}


def _tagged(made, recs, name):
	"""{name, tag}: the full name, and what a page says small in brackets after it: Main or Add-on of a section; Part or Accessory, with the words the name
	itself has in brackets at its end: "Auraline mirror" and "Accessory, bought separately"."""
	first = recs[made["sections"][0][0]]
	if not is_part(made, recs):
		return {"name": name, "tag": _word(first, "unit") if first["kind"] == parts.MODULAR else ""}
	kind, (head, _space, own) = "Accessory" if is_extra(first["id"], recs) else "Part", name.rpartition(" (")
	if not head or not own.endswith(")"):
		return {"name": name, "tag": kind}
	own = own[:-1]
	return {"name": head, "tag": own[:1].upper() + own[1:] if kind.lower() in own.lower() else f"{kind}, {own}"}


def _thing(made, recs):
	"""One product, section or part as the window shows it: its name, and its parts each with its word, colour and code."""
	said, part = describe(made, recs), is_part(made, recs)
	if recs[made["sections"][0][0]]["kind"] == parts.MODULAR and not part:
		said["name"] = about_section(made, recs)["full"]
	return {"made": made, **_tagged(made, recs, said["name"]), "colour": said["colour"], "set": int(not is_single(made)), "part": int(part),
	        "parts": [{"id": i, **_word_of(recs[i]), "code": recs[i]["item"], "qty": q} for i, q in pieces_of(made).items()]}


def move_view(asked, have, sets, made_of, recs, places, mrp=None):
	"""The window Move for these products or parts: {asked: [key], things: {key: see _thing}, now: [{key, at: {place: pieces}}], options: [key], places, every, unpriced}.
	now = they themselves, the other products that start with the same part, and the single parts that fit them. options = only what can be made from
	what stands in now, and its single parts. places = shown at once: the places for samples only when something of it stands in one; every = with them.
	unpriced = the parts without an MRP: a sample of them cannot return to sale (see check_sale)."""
	whole, free, _wrong = standing(have, sets, made_of)
	stands = {}
	for (key, place), n in (*sorted(whole.items()), *sorted(free.items())):
		stands.setdefault(key, {})[place] = int(n)
	near, mains, reach = [r for r in recs.values() if parts.is_accessory(r)], [], set()
	for made in asked:
		first = made["sections"][0][0]
		if not is_single(made) or (_steps(recs[first], near) and not _starts_nothing(recs[first])):
			mains.append(first)
		elif not is_extra(first, recs):  # a part: the products it can complete with what lies alone
			mains += [i for i in stands if i in recs and _required(recs[i]) and first in _reach(i, recs, near)]
	mains = list(dict.fromkeys(mains))
	for i in mains:
		reach |= _reach(i, recs, near)
	every = {**{i: single(i) for i in stands if i in recs}, **{k: made_of[k] for k in stands if k in made_of}}
	mine = [key_of(made) for made in asked]
	keys = [k for k in dict.fromkeys((*mine, *(k for k, made in every.items() if (k in reach or made["sections"][0][0] in mains)))) if k in stands]
	pool = Counter()
	for k in keys:
		for i, q in pieces_of(every[k]).items():
			pool[i] += q * sum(stands[k].values())
	made = {**{k: every[k] for k in keys}, **{key_of(m): m for i in mains if pool[i] for m in makeable(i, pool, recs)}, **{i: single(i) for i in pool}}
	things = {k: _thing(m, recs) for k, m in made.items()}
	sampled = any(use_of(p) in SAMPLES for k in keys for p in stands[k])
	return {"asked": mine, "things": things, "every": list(places), "unpriced": [i for i in pool if mrp is not None and not mrp.get(i)], "now": [{"key": k, "at": stands[k]} for k in keys],
	        "options": sorted(things, key=lambda k: (things[k]["part"], k not in mine, things[k]["name"], things[k]["colour"])),
	        "places": [p for p in places if sampled or use_of(p) in FOR_SALE]}


def place_view(makes, free, recs, places):
	"""One line of New arrivals, to be assigned. makes = [(made, how many are proposed)], free = {id: pieces that came}. start = what they become as proposed,
	the parts no product takes as parts; options = everything that can be made of them, and every part alone."""
	pool = Counter({i: int(n) for i, n in free.items() if n > 0})
	start = [[key_of(m), int(n)] for m, n in makes if n > 0]
	left = Counter(pool)
	for m, n in makes:
		left.subtract({i: q * int(n) for i, q in pieces_of(m).items()})
	start += [[i, n] for i, n in left.items() if n > 0]
	made = {**{key_of(m): m for m, _n in makes}, **{key_of(m): m for i in pool if _required(recs[i]) for m in makeable(i, pool, recs)}, **{i: single(i) for i in pool}}
	things = {k: _thing(m, recs) for k, m in made.items()}
	first = [k for k, _n in start]
	return {"things": things, "free": dict(pool), "start": start,
	        "options": sorted(things, key=lambda k: (things[k]["part"], k not in first, things[k]["name"], things[k]["colour"])), "places": list(places)}


def _read_side(rows, places):
	out, made = Counter(), {}
	try:
		for r in rows:
			key = key_of(r["made"])
			made[key] = r["made"]
			for place, n in r["at"].items():
				if place not in places or n != int(n) or n < 0:
					raise ValueError
				out[(key, place)] += int(n)
	except (KeyError, TypeError, ValueError, IndexError, AttributeError) as e:
		raise StockError("Quantity or location is missing.") from e
	return out, made


def check_now(before, after, have, sets, made_of, places):
	"""The window shows how it stood when it was opened. Somebody else may have moved the same goods since: then nothing is done, else the result would not
	be what the summary said."""
	(was, old), (_new, now) = _read_side(before, places), _read_side(after, places)
	whole, free, _wrong = standing(have, sets, made_of)
	if any(was[(key, p)] != whole.get((key, p), free.get((key, p), 0)) for key in {**old, **now} for p in places):
		raise StockError("Stock changed while this window was open. Close it and select Move again.")


def check_sale(before, after, places, mrp, recs):
	"""A sample returns to sale only with an MRP in AMV Products (owner 3 Jan 2027): without it nobody can quote it."""
	(was, old), (new, now) = _read_side(before, places), _read_side(after, places)
	made, more = {**old, **now}, Counter()
	for side, sign in ((new, 1), (was, -1)):
		for (key, place), n in side.items():
			if use_of(place) in FOR_SALE:
				for i, q in pieces_of(made[key]).items():
					more[i] += sign * q * n
	lacks = [recs[i]["name"] for i, n in more.items() if n > 0 and not mrp.get(i)]
	if lacks:
		raise StockError(f"MRP missing in AMV Products: {', '.join(lacks)}. Without it a sample cannot return to Saleable inventory.")


def _from_to(gone, come):
	"""[(from, to, pieces)] for two {place: pieces}, which then hold what is over."""
	out = []
	for target in come:
		for source in gone:
			n = min(gone[source], come[target])
			if n:
				out.append((source, target, n))
				gone[source] -= n
				come[target] -= n
	return out


def arranging(before, after, places):
	"""The steps from now to new, as the rows of one change: whole products move, others are taken apart (to = ""), single parts move, products are put
	together (from = ""). before / after = [{made, at: {place: pieces}}]. Every piece must have its place again: nothing is lost, nothing counted twice."""
	(was, old), (new, now) = _read_side(before, places), _read_side(after, places)
	made, moved, apart, joined, left, lack = {**old, **now}, [], [], [], {}, {}
	for key in made:
		gone, come = ({p: n for p in places if (n := a[(key, p)] - b[(key, p)]) > 0} for a, b in ((was, new), (new, was)))
		if not key.startswith(SET):
			for side, more in ((left, gone), (lack, come)):
				side.setdefault(key, Counter()).update(more)
			continue
		moved += [{"made": made[key], "pieces": n, "from": a, "to": b} for a, b, n in _from_to(gone, come)]
		apart += [{"made": made[key], "pieces": n, "from": p, "to": ""} for p, n in gone.items() if n]
		joined += [{"made": made[key], "pieces": n, "from": "", "to": p} for p, n in come.items() if n]
		for i, q in pieces_of(made[key]).items():
			for side, more in ((left, gone), (lack, come)):
				side.setdefault(i, Counter()).update({p: q * n for p, n in more.items()})
	singles = []
	for i in dict.fromkeys((*left, *lack)):
		gone, come = left.get(i, Counter()), lack.get(i, Counter())
		if gone.total() != come.total():
			raise StockError("All parts must be assigned. No stock was moved.")
		for p in [p for p in come if p in gone]:  # it lies there already
			n = min(gone[p], come[p])
			gone[p] -= n
			come[p] -= n
		singles += [{"made": single(i), "pieces": n, "from": a, "to": b} for a, b, n in _from_to(gone, come)]
	if not (moved or apart or singles or joined):
		raise StockError("No changes made.")
	return [*moved, *apart, *singles, *joined]


def pieces_changed(kind, rows):
	"""How many pieces a change is about: a product counts once, not again by its parts that went along to be put together."""
	if kind == MADE:
		return sum(r["pieces"] for r in rows if not r["from"])
	if kind not in (MOVE, CHANGED):
		return sum(r["pieces"] for r in rows)
	used, singles, out = Counter(), Counter(), 0
	for r in rows:
		if not r["from"]:
			used.update({(i, r["to"]): q * r["pieces"] for i, q in pieces_of(r["made"]).items()})
		if r["from"] and r["to"] and is_single(r["made"]):
			singles[(r["made"]["sections"][0][0], r["to"])] += r["pieces"]
		elif r["to"]:
			out += r["pieces"]
	return out + (singles - used).total()


def _takes(main, ids, recs):
	"""Can this one stand in the place of the main part, with all the other parts as they are?"""
	rec = recs[main]
	if main == ids[0] or not parts.is_part(rec) or parts.is_loose(rec) or parts.is_accessory(rec) or (rec["kind"] == parts.MODULAR) != (recs[ids[0]]["kind"] == parts.MODULAR):
		return False
	try:
		parts.arrange([main, *ids[1:]], recs, [recs[i] for i in ids[1:] if parts.is_accessory(recs[i])])
	except parts.NotPossible:
		return False
	return True


def unbound(have, sets, made_of):
	"""{(id, place): single pieces}: what is there and not held in a product."""
	out = Counter(have)
	for (key, place), n in sets.items():
		for i, q in pieces_of(made_of[key]).items():
			out[(i, place)] -= q * n
	return out


# ---------- what a change does ----------

def sets_after(rows, sets=None):
	"""{(key, place): pieces} of the products made from parts, out of all approved changes: the only thing ERPNext does not count itself."""
	out = Counter(sets or {})
	for r in rows:
		if r["key"].startswith(SET):
			if r["from"] and use_of(r["from"]) != NEW_ARRIVALS:
				out[(r["key"], r["from"])] -= r["pieces"]
			if r["to"] and use_of(r["to"]) != NEW_ARRIVALS:
				out[(r["key"], r["to"])] += r["pieces"]
	return Counter({k: n for k, n in out.items() if n})


def sold(gone, sets, made_of, recs):
	"""[(key, place, pieces)]: the products made from parts that a delivery took along. gone = {(id, place): pieces}. The largest product first: a chair
	with its swivel is not taken for the chair without it. Was only the one with the swivel there, it goes and its swivel stays, as a line of its own.
	Parts sold alone take no product off; Inventory then says what is no longer complete."""
	left, out, sets = Counter(gone), Counter(), Counter(sets)
	size = lambda key: -sum(pieces_of(made_of[key]).values())
	for bare in (False, True):
		for key, place in sorted(sets, key=lambda x: (size(x[0]), x)):
			extras = extras_in(made_of[key], recs) if bare else []
			if bare and (not extras or is_single(without(made_of[key], extras))):
				continue  # a product of one code is not followed here: only its accessory would be
			needs = pieces_of(without(made_of[key], extras))
			took = min(sets[(key, place)], *(int(left[(i, place)] // q) for i, q in needs.items()))
			if took > 0:
				out[(key, place)] += took
				sets[(key, place)] -= took
				for i, q in needs.items():
					left[(i, place)] -= q * took
	return [(key, place, n) for (key, place), n in out.items()]


def making(made, pieces, source, target, free):
	"""Make complete: the rows of the change. The main part comes from where it lies (source); its parts from any place of the same location: first from where
	the product will stand, then from beside the main part. free = {(id, place): single pieces}."""
	first, left, rows = made["sections"][0][0], Counter(free), []
	near = [(f"{location_of(source)}{SEP}{use}" if location_of(source) else use) for use in (NEW_ARRIVALS, *PLACES)]
	for i, each in pieces_of(made).items():
		need = each * pieces
		for place in [source] if i == first else dict.fromkeys((target, source, *near)):
			n = min(need, max(int(left[(i, place)]), 0))
			if n:
				rows.append({"made": single(i), "pieces": n, "from": place, "to": target})
				need -= n
		if need:  # said by the check, with the name of the part
			rows.append({"made": single(i), "pieces": need, "from": source, "to": target})
	return [*rows, {"made": made, "pieces": pieces, "from": "", "to": target}]


def _make_problems(rows, have, sets, made_of, names, recs):
	"""Single parts become one product: the parts (from, to) and the product itself (only to), all in one location."""
	new, used = [r for r in rows if not r["from"]], [r for r in rows if r["from"]]
	if len(new) != 1 or new[0]["pieces"] < 1 or use_of(new[0]["to"]) not in PLACES or any(not is_single(r["made"]) or r["pieces"] < 1 or r["to"] != new[0]["to"] or use_of(r["from"]) not in USES or location_of(r["from"]) != location_of(r["to"]) for r in used):
		return ["One product is made from single parts of one location."]
	new, asked, taken = new[0], Counter(), Counter()
	for r in used:
		asked[r["key"]] += r["pieces"]
		taken[(r["key"], r["from"])] += r["pieces"]
	if is_single(new["made"]) or asked != Counter({i: q * new["pieces"] for i, q in pieces_of(new["made"]).items()}) or not _rows(new["made"]["sections"][0], recs, True)[1]:
		return [f"{names[new['key']]}: these parts do not make it complete."]
	loose = unbound(have, sets, made_of)
	return [f"{names[new['key']]}: only {max(int(loose[(i, place)]), 0)} of {recs[i]['name']} in {place}." for (i, place), n in taken.items() if loose[(i, place)] < n]


def _parts_problems(rows, have, sets, made_of, names, recs):
	"""Other parts are chosen for a product: it leaves as it was (from) and comes as it is now (to), in one place. What it no longer holds is a single part."""
	old, new = next((r for r in rows if r["from"] and not r["to"]), None), next((r for r in rows if r["to"] and not r["from"]), None)
	if len(rows) != 2 or not old or not new or old["from"] != new["to"] or use_of(new["to"]) not in PLACES or old["pieces"] != new["pieces"] or old["pieces"] < 1:
		return ["The parts of one product are changed in one place."]
	place, n = new["to"], new["pieces"]
	if old["key"] == new["key"]:
		return [f"{names[old['key']]}: nothing is changed."]
	if not _rows(new["made"]["sections"][0], recs, True)[1] and _rows(old["made"]["sections"][0], recs, True)[1]:
		return [f"{names[new['key']]}: these parts do not go together."]
	if old["key"].startswith(SET) and sets[(old["key"], place)] < n:
		return [f"{names[old['key']]}: {sets[(old['key'], place)]} in {place}, {n} asked."]
	free = unbound(have, sets_after([old], sets), made_of)
	return [f"{names[new['key']]}: only {max(int(free[(i, place)]), 0)} of {recs[i]['name']} in {place}." for i, q in pieces_of(new["made"]).items() if free[(i, place)] < q * n]


def change_problems(kind, rows, have, sets, made_of, names, states=None, recs=None):
	"""[sentence] for rows [{key, made, pieces, from, to}]. have = {(id, place): pieces in ERPNext}; sets = sets_after(all approved); made_of = {key: made};
	states = {location: its state}: goods sent to another state need a tax invoice, never only a move."""
	have, sets, out = Counter(have), Counter(sets), []
	if kind == CHANGED:
		return _parts_problems(rows, have, sets, made_of, names, recs)
	if kind == MADE:
		return _make_problems(rows, have, sets, made_of, names, recs)
	off = lambda f, t: use_of(f) in PLACES and not t
	allowed = {ARRIVAL: lambda f, t: use_of(f) == NEW_ARRIVALS and use_of(t) in PLACES, MOVE: lambda f, t: use_of(f) in PLACES and use_of(t) in PLACES and f != t, OFF: off, SOLD: off}[kind]
	def short(r, there, place):
		"""The parts of this row that are not in this place, each said."""
		return [f"{names[r['key']]}: only {max(int(there[(i, place)]), 0)} of {names.get(i, i)} in {place}." for i, q in pieces_of(r["made"]).items() if there[(i, place)] < q * r["pieces"]]

	for r in rows:
		name, a_set = names[r["key"]], r["key"].startswith(SET)
		if r["pieces"] != int(r["pieces"]) or r["pieces"] < 1:
			out.append(f"{name}: enter a valid quantity.")
			continue
		if kind == MOVE and a_set and not r["from"] and use_of(r["to"]) in PLACES:  # put together from the single parts that lie there by now
			lacks = short(r, unbound(have, sets, made_of), r["to"]) if is_whole(r["made"], recs) else [f"{name}: these parts do not make it complete."]
			out += lacks
			sets = sets_after([] if lacks else [r], sets)
			continue
		apart = kind == MOVE and a_set and not r["to"] and use_of(r["from"]) in PLACES  # taken apart where it stands; the rows after it move its parts
		if not (apart or allowed(r["from"], r["to"])) or (kind in (OFF, SOLD) and not a_set):
			out.append(f"{name}: not possible from {r['from'] or 'nowhere'} to {r['to'] or 'nowhere'}.")
			continue
		there, here = ((states or {}).get(location_of(p)) for p in (r["to"], r["from"]))
		if r["to"] and location_of(r["to"]) != location_of(r["from"]) and (not here or here != there):
			out.append(f"{name}: a transfer between locations requires the same state on both. Set the state in each location.")
			continue
		if a_set and use_of(r["from"]) != NEW_ARRIVALS:
			here = sets[(r["key"], r["from"])]
			if here < r["pieces"]:
				out.append(f"{name}: {here} in {r['from']}, {r['pieces']} asked.")
				continue
		if kind not in (OFF, SOLD) and not apart:
			loose = unbound(have, sets, made_of)  # parts of other products in this place are not free
			out += short(r, have if a_set and use_of(r["from"]) != NEW_ARRIVALS else loose, r["from"])
			for i, q in pieces_of(r["made"]).items():
				have[(i, r["from"])] -= q * r["pieces"]
				have[(i, r["to"])] += q * r["pieces"]
		sets = sets_after([r], sets)
	return out


# ---------- Inventory ----------

def standing(have, sets, made_of):
	"""({(key, place): complete products}, {(id, place): single pieces}, [(key, place, products whose parts are no longer all there)]), New arrivals left out."""
	free, whole, wrong = Counter({k: n for k, n in have.items() if use_of(k[1]) in PLACES and n > 0}), {}, []
	for (key, place), n in sorted(sets.items()):
		needs = pieces_of(made_of[key])
		there = max(min([n, *(int(free[(i, place)] // q) for i, q in needs.items())]), 0) if n > 0 else 0
		for i, q in needs.items():
			free[(i, place)] -= q * there
		if there:
			whole[(key, place)] = there
		if there != n:
			wrong.append((key, place, n - there))
	return whole, {k: n for k, n in sorted(free.items()) if n > 0}, wrong


def gst_share(bought, have):
	"""{id: GST as a share of the cost (0.18)}. bought = [(id, pieces, cost, GST)], the oldest first; have = {id: pieces there now}: only the newest purchases
	that cover these pieces count, so goods sold long ago say nothing about what lies here."""
	pieces, costs, gsts = {}, {}, {}
	for i, n, cost, gst in reversed(bought):
		if pieces.get(i, 0) < (have.get(i) or 0) or i not in pieces:
			pieces[i], costs[i], gsts[i] = pieces.get(i, 0) + n, costs.get(i, 0) + cost, gsts.get(i, 0) + gst
	return {i: gsts[i] / costs[i] if costs[i] else 0 for i in pieces}


def inventory(have, rates, sets, made_of, recs, mrp, gst, cpl=None):
	"""(lines, not matching): one line per product and colour. have / rates = {(id, place): pieces / average cost of ERPNext}; mrp, cpl (price list) = {id: each}; gst = {id: share of the cost}.
	A product whose parts are no longer all there (sold or moved in ERPNext itself) is not counted, but said."""
	whole, free, gone = standing(have, sets, made_of)
	lines = {}

	def add(made, place, n):
		key = key_of(made)
		line = lines.get(key)
		if not line:
			first = recs[made["sections"][0][0]]
			line = lines[key] = {"key": key, "made": made, **describe(made, recs), **{k: first.get(k) or "" for k in ("brand", "division", "category", "brand_range", "type", "product")},
			                     "set": int(not is_single(made)), "part": int(is_part(made, recs)), "range": "", "places": {}, "mrp": 0, "parts": []}
			line.update(_tagged(made, recs, line["name"]))
			if first["kind"] == parts.MODULAR and not line["part"]:
				line.update({"range": first["product"], **about_section(made, recs)})
			fitted = extras_in(made, recs)
			chosen = slots(made["sections"][0], {}, recs)
			line["missing"], line["check"] = _missing(chosen), int(any(s.get("check") for s in chosen))
			line["of"] = len(made["sections"][0]) - len(fitted) + len(line["missing"])
			line["change"] = int(len(made["sections"][0]) > 1 or bool(_steps(first, [r for r in recs.values() if parts.is_accessory(r)])))
			line["fits"] = fits_names(first["id"], recs) if is_single(made) and is_extra(first["id"], recs) else []
			line["parts"] = [{"id": i, "accessory": int(i in fitted), "code": recs[i]["item"], "name": recs[i]["name"], **_word_of(recs[i]), "qty": q, "mrp": (mrp.get(i) or 0) * q, "value": 0} for i, q in pieces_of(made).items()]
			line["mrp"] = sum(p["mrp"] for p in line["parts"]) if all(mrp.get(i) for i in pieces_of(made)) else 0
		cost = tax = 0
		for p in line["parts"]:
			value = p["qty"] * (rates.get((p["id"], place)) or 0) * n
			p["value"] += value
			cost += value
			tax += value * (gst.get(p["id"]) or 0)
		line["places"][place] = {"qty": n, "cost": cost, "gst": tax}

	for (key, place), n in whole.items():
		add(made_of[key], place, n)
	for (i, place), n in free.items():
		add(single(i), place, int(n) if n == int(n) else n)
	wrong = [{"key": key, "place": place, "pieces": n, **describe(made_of[key], recs)} for key, place, n in gone]
	for line in lines.values():
		held = sum(p["qty"] for p in line["places"].values())
		for p in line["parts"]:
			p["cost"] = p.pop("value") / held
			p["gst"] = p["cost"] * (gst.get(p["id"]) or 0)
			p.update(inside(p["id"], recs, cpl, p["cost"] / p["qty"], p["gst"] / p["qty"]))
	order = lambda x: (x["part"], x["division"], x["category"], x["type"], x["range"] or x["name"], *(_in_range(recs[x["made"]["sections"][0][0]], x) if x["range"] else ()), x["name"], x["colour"])
	return sorted(lines.values(), key=order), wrong

def unassigned(rows, rates, recs, gst, cpl=None):
	"""What lies in New arrivals, as lines like those of inventory(): the complete products as proposed there, and single parts. rows = the lines of New arrivals."""
	stand = lambda p: f"{location_of(p)}{SEP}{WAREHOUSE}" if location_of(p) else WAREHOUSE  # counted as if it stood in a place
	have, sets, made_of, back = Counter(), Counter(), {}, {stand(r["at"]): r["at"] for r in rows}
	for r in rows:
		for p in r["parts"]:
			have[(p["id"], stand(r["at"]))] += p["have"]
		for m in r["makes"]:
			key = key_of(m["made"])
			if m["pieces"] and key.startswith(SET):
				made_of[key] = m["made"]
				sets[(key, stand(r["at"]))] += m["pieces"]
	lines, _wrong = inventory(have, {(i, p): rates.get((i, back[p])) for i, p in have}, sets, made_of, recs, {}, gst, cpl)
	return [{**line, "places": {back[p]: v for p, v in line["places"].items()}} for line in lines]
