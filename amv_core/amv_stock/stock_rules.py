"""What the billed codes become in our stock: which parts make a product, what it is called, and what we hold where. No database, no Frappe.

Owner's rules (Lantav 4 Procurement Rule Book C4, C5, 1 Jan 2027):
- ERPNext counts and costs every code in every place; a product made of several codes is only held together here, so it can be undone;
- New arrivals offers what fits, a person decides; Inventory shows what we can sell, under the name of the quotation;
- a location is an address (Karnal 118/4); what goods lie there for is its use: New arrivals, Warehouse, Display, Display sample, R&D sample.

A place is written "location · use", and only by its use while the company has one location.

"made" says what one piece is: {"modular": 0, "sections": [[main, part, ...]]} with the IDs of AMV Products; an item that is sold as it is has one ID.
A fixed product is one code, a product with parts holds its codes. Of a modular range we hold the sections, each with its codes: how they stand together
is decided on the quotation. An accessory keeps its own line until it is fitted to a product or section; then it is one of its parts and can be taken
off again. Which parts and accessories fit is data from the feed, never written here."""

import hashlib
import json
from collections import Counter

from amv_core.amv_selling import parts_rules as parts

WAITING, SENT_BACK, APPROVED = "Waiting for approval", "Sent back", "Approved"
NEW_ARRIVALS, WAREHOUSE, DISPLAY = "New arrivals", "Warehouse", "Display"
SAMPLES = ("Display sample", "R&D sample")
FOR_SALE = (WAREHOUSE, DISPLAY)
PLACES = (*FOR_SALE, *SAMPLES)
USES = (NEW_ARRIVALS, *PLACES)
ARRIVAL, MOVE, UNDO, OFF, SOLD = "Arrivals", "Move", "Undo product", "Take off the list", "Delivered"
FIT, UNFIT = "Add accessory", "Remove accessory"
NO_GOODS_MOVE = (OFF, SOLD, FIT, UNFIT)  # only what we hold together changes; ERPNext's count stays as it is
SET, SEP = "set-", " · "


def use_of(place):
	return (place or "").rpartition(SEP)[2]


def location_of(place):
	return (place or "").rpartition(SEP)[0]


def beside(place, use):
	"""The same location, another use."""
	return f"{location_of(place)}{SEP}{use}" if location_of(place) else use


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
		raise StockError("It is not said which product this is.")
	made = {"modular": int(bool(value.get("modular"))), "sections": sections}
	unknown = [i for i in pieces_of(made) if i not in recs]
	if unknown:
		raise StockError(f"{unknown[0]} is not known.")
	if made["modular"]:
		if len({recs[i]["product"] for i in pieces_of(made)}) > 1 or any(recs[i]["kind"] != parts.MODULAR for i in pieces_of(made)):
			raise StockError("Only sections of one modular product can be put together.")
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
	name, _info, sure = parts.configuration(first["product"], placed, recs)
	return {"name": name, "colour": _all_colours([row for rows, _qty in placed for row in rows], recs), "sure": sure and fit}


def _all_colours(rows, recs):
	"""The colour of the whole; where sections differ, all of them: "Grey Oak + Magnolia doors, Alpine White body"."""
	same = parts.colours(rows, recs)
	if same:
		return same
	said = {key: list(dict.fromkeys((recs[i].get("words") or {}).get(key) for i, _role in rows if (recs[i].get("words") or {}).get(key))) for key in ("doors", "body", "colour")}
	return ", ".join(" + ".join(said[key]) + word for key, word in (("doors", " doors"), ("body", " body")) if said[key]) or " + ".join(said["colour"])


SECTION_TYPES = (("dresser", "Dresser"), ("chest of drawers", "Chest of drawers"), ("display unit", "Display and storage unit"))  # by the name of the section


def _types(rec):
	"""The main product type of a modular range with several of them ("Wardrobe" of Kreation X3), else "": the range "Upmods Sofas" says itself what it is."""
	noun = (rec.get("category") or "").split(" ")[0].removesuffix("s")
	return "" if noun.lower() in rec["product"].lower() else noun


def range_name(product, recs):
	"""A modular range: "Kreation X3" has several product types, which stand over its sections; "Upmods sofa" is called so by the feed."""
	mine = [r for r in recs.values() if r["product"] == product]
	if any(r["kind"] == parts.MODULAR and _types(r) for r in mine):
		return product
	return next((r["words"][k] for k in ("range", "noun") for r in mine if (r.get("words") or {}).get(k)), product)


def about_section(made, recs):
	"""{section, section_type, unit}: its name, its product type under the range, and is it a main unit (stands alone) or an add-on (joined to another)."""
	first, name = recs[made["sections"][0][0]], section_of(made, recs)
	main, part = _types(first), (first.get("words") or {}).get("part") or ""
	return {"section": name, "section_type": main and next((t for word, t in SECTION_TYPES if word in name.lower()), main),
	        "unit": next((u for u in ("Main", "Add-on") if part.startswith(f"{u} body")), "")}


def _in_range(rec, about):
	"""The order under a range: its main product type first, main units before add-ons."""
	return (about["section_type"] != _types(rec), about["section_type"], about["unit"] == "Add-on", about["section"])


def section_of(made, recs):
	"""The name of a section under its range, as in the rows of the quotation."""
	return parts.section_name(_rows(made["sections"][0], recs, True)[0], recs)[0]


# ---------- accessories: what may be there but need not ----------

def _optional(rec):
	return parts.split_links(rec.get("optional"))


def _required(rec):
	return {o for s in parts.steps(rec) if s["required"] for o in s["options"]}


def is_extra(i, recs):
	"""An accessory: the feed names it as one, or only as a part that may be added."""
	return parts.is_accessory(recs[i]) or (any(i in o for r in recs.values() for o in _optional(r)) and not any(i in _required(r) for r in recs.values()))


def may_add(ids, i, recs):
	"""Does this accessory fit the product or section, and is its place there still free?"""
	rec = recs[i]
	if _required(rec):
		return False
	if parts.is_accessory(rec):
		same = any(parts.is_accessory(recs[o]) and parts.plain_variant(recs[o]) == parts.plain_variant(rec) for o in ids[1:])
		return not same and any(ids[0] in o for o in parts.split_links(rec["accessory_for"]))
	return any(i in options and not set(options) & set(ids) for o in ids for options in _optional(recs[o]))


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


# ---------- New arrivals: what fits together ----------

class _Arrivals:
	def __init__(self, free, recs, lots, prefer):
		self.left = Counter({i: int(n) for i, n in free.items() if n > 0})
		self.recs, self.prefer = recs, prefer or {}
		self.lots = {i: [dict(x) for x in rows] for i, rows in lots.items()}
		self.orders = {i: {x.get("order") for x in rows} - {None, ""} for i, rows in lots.items()}
		self.out = []

	def _needs(self, i):
		return any(s["required"] for s in parts.steps(self.recs[i]))

	def _best(self, options, near, main, left):
		"""Of the parts that are here: the one the person chose, the same colour, the same order."""
		wanted, rec = self.prefer.get(main) or [], self.recs[near]
		here = [o for o in options if left[o] > 0 and o in self.recs]
		return sorted(here, key=lambda o: (o not in wanted, (self.recs[o]["colour"] or "") != (rec["colour"] or ""),
		                                   not (self.orders.get(o, set()) & self.orders.get(near, set())), o))

	def _complete(self, main):
		"""One piece with its parts -> (IDs, what is missing, {part: the others here that fit as well}, parts the person added)"""
		left = Counter(self.left)
		left[main] -= 1
		ids, missing, others, added = [main], [], {}, []

		def follow(i):
			for step in parts.steps(self.recs[i]):
				here = self._best(step["options"], i, main, left)
				if not step["required"]:
					here = [o for o in here if o in (self.prefer.get(main) or [])]
					added.extend(here[:1])
				elif not here:
					missing.append(parts.label([self.recs[o] for o in step["options"] if o in self.recs] or [self.recs[i]]))
				if not here:
					continue
				if step["required"] and len(here) > 1:
					others[here[0]] = here
				left[here[0]] -= 1
				ids.append(here[0])
				follow(here[0])

		follow(main)
		for i in self.prefer.get(main) or []:  # an accessory that names the product itself, such as a mirror
			if i in self.recs and left[i] > 0 and i not in ids and not missing and parts.is_accessory(self.recs[i]) and may_add(ids, i, self.recs):
				left[i] -= 1
				ids.append(i)
				added.append(i)
		return ids, missing, others, added

	def _take(self, ids, n):
		"""n pieces of these parts leave what is free -> their bills, the oldest goods first."""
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

	def _add(self, kind, ids, n, modular=0, **more):
		made = {"modular": modular, "sections": ids}
		count, bills = pieces_of(made), self._take([i for section in ids for i in section], n)
		first = self.recs[ids[0][0]]
		said = describe(made, self.recs) if kind in ("make", "ready") else {"name": parts.without_colour(first["name"], first["colour"]), "colour": first["colour"] or "", "sure": True}
		self.out.append({
			"kind": kind, "made": made, "key": key_of(made), "pieces": n, **said, **{k: first.get(k) or "" for k in ("brand", "division", "category")},
			"bills": sorted({b for found in bills.values() for b in found}),
			"parts": [{"id": i, "code": self.recs[i]["item"], "name": self.recs[i]["name"], "qty": q, "bills": list(dict.fromkeys(bills[i]))} for i, q in count.items()],
			**more,
		})

	def products(self):
		"""Products of their own with their parts: a body with its doors, a backrest with its seat and legs."""
		mains = [i for i in self.left if self.recs[i]["kind"] != parts.MODULAR and not parts.is_loose(self.recs[i]) and not parts.is_accessory(self.recs[i]) and self._needs(i)]
		inside = {o for i in mains for s in parts.steps(self.recs[i]) for o in s["options"]}
		for main in sorted(mains, key=lambda i: (i in inside, i)):  # a headboard takes the bed base before the base stands alone
			while self.left[main] > 0:
				ids, missing, others, added = self._complete(main)
				n = min(self.left[i] // q for i, q in Counter(ids).items())
				if missing:
					self._add("wait", [ids], n, missing=missing)
				else:
					self._add("make", [ids], n, choices={i: [{"id": o, "name": self.recs[o]["name"]} for o in found] for i, found in others.items()},
					          added=self._added(main, added))

	def _added(self, main, added):
		return [{"id": i, "name": self.recs[i]["name"], "main": main} for i in added]

	def modular(self):
		"""Everything of one modular range that is here: its complete sections, each with its parts. Parts that no section takes by the records are shown
		with the section that still lacks some, for a person to check."""
		for product in sorted({self.recs[i]["product"] for i in self.left if self.left[i] > 0 and self.recs[i]["kind"] == parts.MODULAR}):
			mine = [i for i in sorted(self.left) if self.left[i] > 0 and self.recs[i]["kind"] == parts.MODULAR and self.recs[i]["product"] == product]
			before, found, chosen = Counter(self.left), [], []
			for main in (i for i in mine if not parts.is_loose(self.recs[i])):
				while self.left[main] > 0:
					ids, missing, _others, added = self._complete(main)
					chosen += self._added(main, added)
					found.append((ids, missing))
					for i in ids:
						self.left[i] -= 1
			rest = [i for i in mine if parts.is_loose(self.recs[i]) and not is_extra(i, self.recs) for _n in range(self.left[i])]
			own = [i for i in rest if (self.recs[i].get("words") or {}).get("section")]  # a connector or a panel stands as a section of its own
			rest = [i for i in rest if i not in own]
			self.left = before
			lacking, check = [x for x in found if x[1]], []
			if lacking and rest:
				check = list(dict.fromkeys(self.recs[i]["name"] for i in rest))
				lacking[0][0].extend(rest)
				lacking = []
			sections = [x[0] for x in found if x not in lacking]
			if sections:
				sections += [[i] for i in own]
				made = [{"modular": int(len(s) > 1), "sections": [s]} for s in sections]
				about = sorted(((about_section(m, self.recs), m) for m in made), key=lambda x: _in_range(self.recs[x[1]["sections"][0][0]], x[0]))
				sections = [m["sections"][0] for _a, m in about]
				self._add("make", sections, 1, modular=1, sections=[{"ids": m["sections"][0], "name": a["section"], **a, "colour": describe(m, self.recs)["colour"]} for a, m in about], check=check, added=chosen)
				self.out[-1]["name"] = range_name(product, self.recs)
			for ids, missing in lacking:
				self._add("wait", [ids], 1, modular=1, missing=missing)
				self.out[-1]["name"] = describe({"modular": 1, "sections": [ids]}, self.recs, whole=True)["name"]

	def others(self):
		"""What is left: complete goods, accessories and parts that fit several products, and parts whose product is not here."""
		extra = {i for i, n in self.left.items() if n > 0 and is_extra(i, self.recs)}
		for i in sorted((i for i, n in self.left.items() if n > 0), key=lambda i: (i in extra, i)):  # the products first: an accessory looks for one
			while self.left[i] > 0 and i not in extra:
				ids, missing, _others, added = self._complete(i)
				if missing or not added:
					break
				self._add("make", [ids], min(self.left[o] for o in ids), added=self._added(i, added))
			rec, n = self.recs[i], self.left[i]
			if n <= 0:
				continue
			if i in extra:
				sections = [(x, s) for x in self.out if x["kind"] in ("make", "ready") for s in x["made"]["sections"]]
				choices = {s[0]: {"id": s[0], "name": x["name"]} for x, s in sections if may_add(s, i, self.recs)}
				self._add("assign" if choices else "ready", [[i]], n, choices=list(choices.values()), accessory=1)
				continue
			owners = [r for r in self.recs.values() if r["id"] != i and any(i in s["options"] for s in parts.steps(r))]
			if not parts.is_loose(rec) or not owners:
				self._add("ready", [[i]], n)
				continue
			takers = [x for x in self.out if x["kind"] == "make" and not x["made"]["modular"]
			          and any(i in s["options"] for p in x["made"]["sections"][0] for s in parts.steps(self.recs[p]))]
			must = [r for r in owners if any(i in s["options"] and s["required"] for s in parts.steps(r))]
			if must and not takers:
				self._add("wait", [[i]], n, missing=sorted({r["product"] for r in must})[:3])
			else:
				self._add("assign", [[i]], n, choices=[{"id": x["made"]["sections"][0][0], "name": x["name"]} for x in takers])


def suggest(free, recs, lots=None, prefer=None):
	"""Everything in New arrivals, each piece once. free = {id: pieces}; recs = these products and all they are linked with; lots = {id: [{bill, order, qty}]}, the
	oldest first; prefer = {main part: [parts the person chose for it]}. kind: make, ready (complete), assign (fits several products), wait (parts missing)."""
	a = _Arrivals(free, recs, lots or {}, prefer)
	a.products()
	a.modular()
	a.others()
	return sorted(a.out, key=lambda x: x["name"])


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


def _fit_problems(kind, rows, have, sets, made_of, names, recs):
	"""An accessory is added or removed: the product as it was leaves (from), the product as it is now comes (to), in one place."""
	old, new = next((r for r in rows if r["from"] and not r["to"]), None), next((r for r in rows if r["to"] and not r["from"]), None)
	if len(rows) != 2 or not old or not new or old["from"] != new["to"] or use_of(new["to"]) not in PLACES or old["pieces"] != new["pieces"] or old["pieces"] < 1:
		return ["An accessory is added to or removed from one product in one place."]
	place, n = new["to"], new["pieces"]
	small, large = (old, new) if kind == FIT else (new, old)
	more = list((pieces_of(large["made"]) - pieces_of(small["made"])).elements())
	if len(more) != 1 or key_of(without(large["made"], more)) != small["key"] or not may_add(small["made"]["sections"][0], more[0], recs):
		return [f"{names[small['key']]}: this accessory does not fit."]
	if old["key"].startswith(SET) and sets[(old["key"], place)] < n:
		return [f"{names[old['key']]}: {sets[(old['key'], place)]} in {place}, {n} asked."]
	bound = Counter()
	for (key, at), held in sets_after([old], sets).items():
		for i, q in pieces_of(made_of[key]).items() if at == place else ():
			bound[i] += q * held
	return [f"{names[new['key']]}: only {max(int(have[(i, place)] - bound[i]), 0)} of {recs[i]['name']} in {place}." for i, q in pieces_of(new["made"]).items() if have[(i, place)] - bound[i] < q * n]


def change_problems(kind, rows, have, sets, made_of, names, states=None, recs=None):
	"""[sentence] for rows [{key, made, pieces, from, to}]. have = {(id, place): pieces in ERPNext}; sets = sets_after(all approved); made_of = {key: made};
	states = {location: its state}: goods sent to another state need a tax invoice, never only a move."""
	have, sets, out = Counter(have), Counter(sets), []
	if kind in (FIT, UNFIT):
		return _fit_problems(kind, rows, have, sets, made_of, names, recs)
	off = lambda f, t: use_of(f) in PLACES and not t
	allowed = {ARRIVAL: lambda f, t: use_of(f) == NEW_ARRIVALS and use_of(t) in PLACES, MOVE: lambda f, t: use_of(f) in PLACES and (use_of(t) in PLACES or t == beside(f, NEW_ARRIVALS)) and f != t,
	           UNDO: lambda f, t: use_of(f) in PLACES and t == beside(f, NEW_ARRIVALS), OFF: off, SOLD: off}[kind]
	for r in rows:
		name, a_set = names[r["key"]], r["key"].startswith(SET)
		if r["pieces"] != int(r["pieces"]) or r["pieces"] < 1:
			out.append(f"{name}: how many pieces?")
			continue
		if not allowed(r["from"], r["to"]) or (kind in (UNDO, OFF, SOLD) and not a_set) or (kind == MOVE and a_set and use_of(r["to"]) == NEW_ARRIVALS):
			out.append(f"{name}: not possible from {r['from'] or 'nowhere'} to {r['to'] or 'nowhere'}.")
			continue
		there, here = ((states or {}).get(location_of(p)) for p in (r["to"], r["from"]))
		if r["to"] and location_of(r["to"]) != location_of(r["from"]) and (not here or here != there):
			out.append(f"{name}: a move to another location needs the same state on both, and the state is written on each location.")
			continue
		if a_set and use_of(r["from"]) != NEW_ARRIVALS:
			here = sets[(r["key"], r["from"])]
			if here < r["pieces"]:
				out.append(f"{name}: {here} in {r['from']}, {r['pieces']} asked.")
				continue
		if kind not in (OFF, SOLD):
			bound = Counter()  # parts of other products in this place are not free
			for (key, place), n in sets.items():
				if place == r["from"]:
					for i, q in pieces_of(made_of[key]).items():
						bound[i] += q * n
			for i, q in pieces_of(r["made"]).items():
				free = have[(i, r["from"])] - (0 if a_set and use_of(r["from"]) != NEW_ARRIVALS else bound[i])
				if free < q * r["pieces"]:
					out.append(f"{name}: only {max(int(free), 0)} of {names.get(i, i)} in {r['from']}.")
				have[(i, r["from"])] -= q * r["pieces"]
				have[(i, r["to"])] += q * r["pieces"]
		sets = sets_after([r], sets)
	return out


# ---------- Inventory ----------

def inventory(have, rates, sets, made_of, recs, mrp, gst):
	"""(lines, not matching): one line per product and colour. have / rates = {(id, place): pieces / average cost of ERPNext}; mrp, gst = {id: each}.
	A product whose parts are no longer all there (sold or moved in ERPNext itself) is not counted, but said."""
	free, lines, wrong = Counter({k: n for k, n in have.items() if use_of(k[1]) in PLACES and n > 0}), {}, []

	def add(made, place, n):
		key = key_of(made)
		line = lines.get(key)
		if not line:
			first = recs[made["sections"][0][0]]
			line = lines[key] = {"key": key, "made": made, **describe(made, recs), **{k: first.get(k) or "" for k in ("brand", "division", "category", "type")},
			                     "set": int(not is_single(made)), "part": int(is_single(made) and parts.is_part(first)), "range": "", "places": {}, "mrp": 0, "parts": []}
			if first["kind"] == parts.MODULAR:
				line.update({"range": first["product"], "range_name": range_name(first["product"], recs), **about_section(made, recs)})
			fitted = extras_in(made, recs)
			line["extras"] = [{"id": i, "name": parts.without_colour(recs[i]["name"], recs[i]["colour"])} for i in fitted]
			line["undo"] = int(len(made["sections"][0]) - len(fitted) > 1)  # a product of one code with its accessory is not taken apart, the accessory is removed
			line["fits"] = fits_names(first["id"], recs) if is_single(made) and is_extra(first["id"], recs) else []
			line["parts"] = [{"id": i, "accessory": int(i in fitted), "code": recs[i]["item"], "name": recs[i]["name"], "qty": q, "mrp": (mrp.get(i) or 0) * q, "value": 0, "gst": (gst.get(i) or 0) * q} for i, q in pieces_of(made).items()]
			line["mrp"] = sum(p["mrp"] for p in line["parts"]) if all(mrp.get(i) for i in pieces_of(made)) else 0
		cost = 0
		for p in line["parts"]:
			value = p["qty"] * (rates.get((p["id"], place)) or 0)
			p["value"] += value * n
			cost += value * n
			free[(p["id"], place)] -= p["qty"] * n
		line["places"][place] = {"qty": n, "cost": cost, "gst": n * sum(p["gst"] for p in line["parts"])}

	for (key, place), n in sorted(sets.items()):
		made = made_of[key]
		whole = max(min([n, *(int(free[(i, place)] // q) for i, q in pieces_of(made).items())]), 0) if n > 0 else 0
		if whole:
			add(made, place, whole)
		if whole != n:
			wrong.append({"key": key, "place": place, "pieces": n - whole, **describe(made, recs)})
	for (i, place), n in sorted(free.items()):
		if n > 0:
			add(single(i), place, int(n) if n == int(n) else n)
	for line in lines.values():
		held = sum(p["qty"] for p in line["places"].values())
		for p in line["parts"]:
			p["cost"] = p.pop("value") / held
	spare = [x for x in lines.values() if x["fits"]]
	for line in lines.values():
		for place, held in line["places"].items():
			held["add"] = [{"id": a["key"], "name": a["name"], "qty": a["places"][place]["qty"]} for a in spare if a is not line and place in a["places"] and may_add(line["made"]["sections"][0], a["key"], recs)]
	order = lambda x: (x["division"], x["category"], x["type"], x["range"] or x["name"], *(_in_range(recs[x["made"]["sections"][0][0]], x) if x["range"] else ()), x["name"], x["colour"])
	return sorted(lines.values(), key=order), wrong
