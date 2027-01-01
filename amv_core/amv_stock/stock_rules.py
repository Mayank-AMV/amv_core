"""What the billed codes become in our stock: which parts make a product, what it is called, and what we hold where. No database, no Frappe.

Owner's rules (Lantav 4 Procurement Rule Book C4, C5, 1 Jan 2027):
- ERPNext counts and costs every code in every place; a product made of several codes is only held together here, so it can be undone;
- New arrivals offers what fits, a person decides; Inventory shows what we can sell, under the name of the quotation;
- a location is an address (Karnal 118/4); what goods lie there for is its use: New arrivals, Warehouse, Display, Display sample, R&D sample.

A place is written "location · use", and only by its use while the company has one location.

"made" says what one piece is: {"modular": 0, "sections": [[main, part, ...], ...]} with the IDs of AMV Products. A modular product has several
sections; anything else has one; an item that is sold as it is has one ID. Which parts fit is data from the feed, never written here."""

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
	elif len(sections) > 1:
		raise StockError("Only a modular product has several sections.")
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
			"kind": kind, "made": made, "key": key_of(made), "pieces": n, **said,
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
					          added=[{"id": i, "name": self.recs[i]["name"]} for i in added])

	def modular(self):
		"""Everything of one modular range that is here: its complete sections as one product. Parts that no section takes by the records are shown
		with the section that still lacks some, for a person to check."""
		for product in sorted({self.recs[i]["product"] for i in self.left if self.left[i] > 0 and self.recs[i]["kind"] == parts.MODULAR}):
			mine = [i for i in sorted(self.left) if self.left[i] > 0 and self.recs[i]["kind"] == parts.MODULAR and self.recs[i]["product"] == product]
			before, found = Counter(self.left), []
			for main in (i for i in mine if not parts.is_loose(self.recs[i])):
				while self.left[main] > 0:
					ids, missing, _others, _added = self._complete(main)
					found.append((ids, missing))
					for i in ids:
						self.left[i] -= 1
			rest = [i for i in mine if parts.is_loose(self.recs[i]) for _n in range(self.left[i])]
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
				shown = [{"ids": s, **describe({"modular": 1, "sections": [s]}, self.recs)} for s in sections]
				self._add("make", sections, 1, modular=1, sections=shown, check=check)
			for ids, missing in lacking:
				self._add("wait", [ids], 1, modular=1, missing=missing)
				self.out[-1]["name"] = describe({"modular": 1, "sections": [ids]}, self.recs, whole=True)["name"]

	def others(self):
		"""What is left: complete goods, parts that fit several products, and parts whose product is not here."""
		for i in sorted(i for i, n in self.left.items() if n > 0):
			rec, n = self.recs[i], self.left[i]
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


def sold(gone, sets, made_of):
	"""[(key, place, pieces)]: the products made from parts that a delivery took along. gone = {(id, place): pieces}. The largest product first: a chair
	with its swivel is not taken for the chair without it. Parts sold alone take no product off; Inventory then says what is no longer complete."""
	left, out = Counter(gone), []
	for (key, place), n in sorted(sets.items(), key=lambda x: (-sum(pieces_of(made_of[x[0][0]]).values()), x[0])):
		parts_of_it = pieces_of(made_of[key])
		took = min(n, *(int(left[(i, place)] // q) for i, q in parts_of_it.items()))
		if took > 0:
			out.append((key, place, took))
			for i, q in parts_of_it.items():
				left[(i, place)] -= q * took
	return out


def change_problems(kind, rows, have, sets, made_of, names, states=None):
	"""[sentence] for rows [{key, made, pieces, from, to}]. have = {(id, place): pieces in ERPNext}; sets = sets_after(all approved); made_of = {key: made};
	states = {location: its state}: goods sent to another state need a tax invoice, never only a move."""
	have, sets, out = Counter(have), Counter(sets), []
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
			                     "set": int(not is_single(made)), "part": int(is_single(made) and parts.is_part(first)), "places": {}, "mrp": 0, "parts": []}
			line["parts"] = [{"id": i, "code": recs[i]["item"], "name": recs[i]["name"], "qty": q, "mrp": (mrp.get(i) or 0) * q, "value": 0, "gst": (gst.get(i) or 0) * q} for i, q in pieces_of(made).items()]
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
	order = lambda x: (x["division"], x["category"], x["type"], x["name"], x["colour"])
	return sorted(lines.values(), key=order), wrong
