"""What goes together: the links between products that come from the feed (5.2 ERP feed, "product configuration"). Pure Python: no database, no Frappe.

A link field holds our own IDs: "A / B" = choose one of these, " + " = the next choice, "A / B & C" = A alone, or B and with it C (a 258 high body takes
one long door, or a 198 high door with a 60 high door above it; the C of another option may be taken in its place). The quotation page (amv_selling/parts_rules.py) puts
products together by them; the page Product configuration shows them, so a gap is seen before a quotation is made."""

from amv_core.amv_products.rules import FITS, line_state

PART = "part: "  # a variant that is no product of its own starts with this
BLOCKED = "not quoted until"  # the feed's note on a product the brand has to confirm first: quoted without its price, never ordered
WITH_PARTS, MODULAR, ACCESSORIES, PARTS, SINGLE = KINDS = ("Products with parts", "Modular products", "Accessories", "Parts", "Size or note only")
MUST, MAY, BELONGS, USED = "Must have", "Can have", "Belongs to", "Chosen with"
READY, NOT_READY = "Ready", "Needs a look"


def choices_of(text):
	"""'A / B & C + D' -> [(['A', 'B'], {'B': ['C']}), (['D'], {})]: the options of each choice, and what an option brings with it."""
	out = []
	for choice in (text or "").split(" + "):
		options = [o.split(" & ") for o in choice.split(" / ") if o]
		if options:
			out.append((list(dict.fromkeys(o[0] for o in options)), {o[0]: o[1:] for o in options if len(o) > 1}))
	return out


def split_links(text):
	"""'A / B & C + D' -> [['A', 'B'], ['D']]: what is chosen; what an option brings with it is not chosen by itself."""
	return [options for options, _brings in choices_of(text)]


def linked_ids(text):
	"""Every ID a link field names, also what an option brings with it."""
	return [i for options, brings in choices_of(text) for i in (*options, *(x for more in brings.values() for x in more))]


def _choices(row):
	"""[(what, [IDs])] - a part (a body, a headboard) cannot stand without what it goes with; a product that is sold alone can."""
	part = (row.get("lantav_variant") or "").startswith(PART)
	out = []
	for what, key in ((MUST, "lantav_needs"), (MUST if part else MAY, "lantav_goes_with"), (MAY, "lantav_optional"), (BELONGS, "lantav_accessory_for")):
		out += [(what, list(dict.fromkeys([*options, *(x for more in brings.values() for x in more)]))) for options, brings in choices_of(row.get(key))]
	return out


def _kind(row, choices, used):
	if row.get("lantav_accessory_for"):
		return ACCESSORIES
	if choices:
		return MODULAR if row.get("lantav_kind") == "Modular" else WITH_PARTS
	return PARTS if used or (row.get("lantav_variant") or "").startswith(PART) else SINGLE


def _reasons(row, choices, used, state):
	out = []
	if BLOCKED in (row.get("lantav_note") or ""):
		out.append("Quoted without a price")
	if state[row["name"]] != "On":
		out.append("Waits for approval" if state[row["name"]] == "Waiting" else "Switched off")
	for what, ids in choices:
		on = any(state.get(i) == "On" for i in ids)
		if what == MUST and not on:
			out.append("No part to choose is approved")
		if what == BELONGS and not on:
			out.append("Its product is not approved")
	# a part that still waits (no code from the brand yet) is named by no product for that very reason: said once is enough
	if state[row["name"]] == "On" and not choices and not used and (row.get("lantav_variant") or "").startswith(PART):
		out.append("No product here uses it")
	return list(dict.fromkeys(out))


def what_goes_together(rows):
	"""All products -> the lines of the page, one per product the feed says something about: {row, kind, choices, reasons, status}."""
	state = {r["name"]: line_state(r) for r in rows}
	users = {}
	for r in rows:
		for what, ids in _choices(r):
			if what != BELONGS:
				for i in ids:
					users.setdefault(i, []).append(r["name"])
	out = []
	for r in rows:
		if not any(r.get(key) for key in FITS):
			continue
		choices, used = _choices(r), list(dict.fromkeys(users.get(r["name"], [])))
		reasons = _reasons(r, choices, used, state)
		kind = _kind(r, choices, used)
		shown = choices or ([(USED, used)] if used else [])
		out.append({"row": r, "kind": kind, "choices": [{"what": what, "ids": ids} for what, ids in shown], "reasons": reasons,
		            "status": NOT_READY if reasons else READY})
	return sorted(out, key=lambda x: KINDS.index(x["kind"]))