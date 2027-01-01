"""What the billed codes become in our stock (no database, they also run on a PC), on invented products."""

import unittest
from collections import Counter

from amv_core.amv_stock import stock_rules as rules

A, W, D = rules.NEW_ARRIVALS, rules.WAREHOUSE, rules.DISPLAY


def rec(i, name, colour="", **more):
	return {"id": i, "item": f"C-{i}", "name": f"{name} ({colour})" if colour else name, "image": "", "product": "", "variant": "", "colour": colour, "kind": "With parts", "size": "", "needs": "", "goes_with": "",
	        "optional": "", "accessory_for": "", "quote_name": "", "note": "", "words": {}, "type": "Chairs", "division": "Home", "category": "Seats", "brand": "B", **more}


RECS = {r["id"]: r for r in (
	rec("bench", "Bench", "Red", kind="Fixed"),
	rec("back-a", "Ana back", "Red", variant="part: Ana back", goes_with="seat-r / seat-g + legs", optional="swivel", quote_name="Ana chair", product="Ana"),
	rec("back-b", "Bea back", "Green", variant="part: Bea back", goes_with="seat-r / seat-g + legs", optional="swivel", quote_name="Bea chair", product="Bea"),
	rec("seat-r", "Seat", "Red", variant="part: Seat", product="Chair parts"),
	rec("seat-g", "Seat", "Green", variant="part: Seat", product="Chair parts"),
	rec("legs", "Legs", variant="part: Legs", product="Chair parts"),
	rec("swivel", "Swivel", variant="part: Swivel", product="Chair parts", words={"with": "swivel"}),
	rec("body-1", "Row body 1", kind="Modular", product="Row", variant="part: body 1", goes_with="door-1", optional="tray", words={"range": "Row wardrobe", "short": "90W", "section": "Unit", "body": "White", "category": "Wardrobes", "unit": "Main"}, category="Wardrobes"),
	rec("body-2", "Row body 2", kind="Modular", product="Row", variant="part: body 2", goes_with="door-2", words={"range": "Row wardrobe", "short": "45W", "section": "Low unit", "body": "White", "category": "Dressers", "unit": "Add-on"}, category="Wardrobes"),
	rec("door-1", "Row door 1", kind="Modular", product="Row", variant="part: door 1", words={"doors": "Oak"}),
	rec("door-2", "Row door 2", kind="Modular", product="Row", variant="part: door 2", words={"doors": "Grey"}),
	rec("mirror", "Bench mirror", kind="Fixed", variant="part: mirror", accessory_for="bench", product="Bench", words={"with": "mirror"}),
	rec("tray", "Row tray", kind="Modular", product="Row", variant="part: tray"),
	rec("door-x", "Row door x", kind="Modular", product="Row", variant="part: door x", words={"doors": "Grey"}),
)}


def found(free, **more):
	return {(r["kind"], r["name"]): r for r in rules.suggest(free, RECS, **more)}


class TestArrivals(unittest.TestCase):
	def test_every_piece_stands_there_once(self):
		free = {"bench": 2, "back-a": 2, "back-b": 1, "seat-r": 2, "seat-g": 1, "legs": 3, "swivel": 2}
		rows = rules.suggest(free, RECS)
		self.assertEqual(sum((Counter({i: q * r["pieces"] for i, q in rules.pieces_of(r["made"]).items()}) for r in rows), Counter()), Counter(free))

	def test_parts_become_products_by_colour(self):
		rows = found({"back-a": 2, "back-b": 1, "seat-r": 2, "seat-g": 1, "legs": 3})
		self.assertEqual((rows[("make", "Ana chair")]["pieces"], rows[("make", "Ana chair")]["made"]["sections"]), (2, [["back-a", "seat-r", "legs"]]))
		self.assertEqual(rows[("make", "Bea chair")]["made"]["sections"], [["back-b", "seat-g", "legs"]])

	def test_a_part_for_several_products_is_asked_then_given(self):
		free = {"back-a": 2, "back-b": 1, "seat-r": 2, "seat-g": 1, "legs": 3, "swivel": 1}
		self.assertEqual({c["id"] for c in found(free)[("assign", "Swivel")]["choices"]}, {"back-a", "back-b"})
		rows = found(free, prefer={"back-a": ["swivel"]})
		self.assertEqual((rows[("make", "Ana chair with swivel")]["pieces"], rows[("make", "Ana chair")]["pieces"]), (1, 1))
		self.assertEqual(rows[("make", "Ana chair with swivel")]["added"], [{"id": "swivel", "name": "Swivel", "main": "back-a"}])
		self.assertNotIn(("assign", "Swivel"), rows)

	def test_the_person_may_take_the_other_part(self):
		free = {"back-a": 1, "seat-r": 1, "seat-g": 1, "legs": 1}
		self.assertEqual([c["id"] for c in found(free)[("make", "Ana chair")]["choices"]["seat-r"]], ["seat-r", "seat-g"])
		self.assertEqual(found(free, prefer={"back-a": ["seat-g"]})[("make", "Ana chair")]["made"]["sections"], [["back-a", "seat-g", "legs"]])

	def test_what_is_missing_is_said_both_ways(self):
		self.assertEqual(found({"back-a": 1, "seat-r": 1})[("wait", "Ana back")]["missing"], ["Legs"])
		self.assertEqual(found({"legs": 4})[("wait", "Legs")]["missing"], ["Ana", "Bea"])

	def test_bills_oldest_goods_first(self):
		lots = {"bench": [{"bill": "1", "order": "", "qty": 1}, {"bill": "2", "order": "", "qty": 1}]}
		self.assertEqual(found({"bench": 2}, lots=lots)[("ready", "Bench")]["bills"], ["1", "2"])

	def test_modular_by_range_with_its_sections(self):
		row = found({"body-1": 1, "body-2": 1, "door-1": 1, "door-2": 1, "tray": 1}, prefer={"body-1": ["tray"]})[("make", "Row")]
		self.assertEqual((len(row["sections"]), row["colour"], row["check"], row["sure"]), (2, "Oak + Grey doors, White body", [], True))
		self.assertEqual(row["added"], [{"id": "tray", "name": "Row tray", "main": "body-1"}])

	def test_two_products_of_a_modular_range_arrive_as_one(self):
		joined = {i: {**r, "brand_range": "Row", "product": "Row Dresser" if i in ("body-2", "door-2") else r["product"],
			"words": {**r["words"], "modular_range": True, **({"whole": "Row"} if i in ("body-2", "door-2") else {})}} if r["product"] == "Row" else r for i, r in RECS.items()}
		rows = rules.suggest({"body-1": 1, "body-2": 1, "door-1": 1, "door-2": 1}, joined)
		self.assertEqual([(r["kind"], r["name"], len(r["sections"])) for r in rows], [("make", "Row", 2)])

	def test_an_accessory_looks_for_its_product(self):
		rows = found({"bench": 2, "mirror": 1, "body-1": 1, "door-1": 1, "tray": 1})
		self.assertEqual([(rows[k]["accessory"], [c["id"] for c in rows[k]["choices"]]) for k in (("assign", "Bench mirror"), ("assign", "Row tray"))], [(1, ["bench"]), (1, ["body-1"])])
		rows = found({"bench": 2, "mirror": 1}, prefer={"bench": ["mirror"]})
		self.assertEqual((rows[("make", "Bench with mirror")]["pieces"], rows[("ready", "Bench")]["pieces"], len(rows)), (1, 1, 2))
		self.assertEqual([k for k in found({"mirror": 1, "swivel": 1})], [("ready", "Bench mirror"), ("ready", "Swivel")])  # no product here: a line of its own

	def test_parts_outside_the_records_are_shown_to_check(self):
		row = found({"body-1": 1, "body-2": 1, "door-1": 1, "door-x": 1})[("make", "Row")]
		self.assertEqual((row["check"], row["sure"]), (["Row door x"], False))

	def test_a_section_without_its_doors_waits(self):
		self.assertEqual(found({"body-1": 1, "body-2": 1, "door-1": 1})[("wait", "Row wardrobe (45W)")]["missing"], ["door 2"])


CHAIR = {"modular": 0, "sections": [["back-a", "seat-r", "legs"]]}
KEY = rules.key_of(CHAIR)
NAMES = {**{i: r["name"] for i, r in RECS.items()}, KEY: "Ana chair"}


def row(made, n, source, target):
	return {"key": rules.key_of(made), "made": made, "pieces": n, "from": source, "to": target}


class TestChanges(unittest.TestCase):
	def problems(self, kind, rows, have, sets=None):
		return rules.change_problems(kind, rows, have, sets or {}, {KEY: CHAIR}, NAMES)

	def test_key_does_not_depend_on_the_order_of_the_parts(self):
		self.assertEqual(KEY, rules.key_of({"modular": 0, "sections": [["back-a", "legs", "seat-r"]]}))
		self.assertEqual(rules.key_of(rules.single("bench")), "bench")

	def test_arrivals_need_their_parts(self):
		have = {("back-a", A): 2, ("seat-r", A): 2, ("legs", A): 1}
		self.assertEqual(self.problems(rules.ARRIVAL, [row(CHAIR, 1, A, W)], have), [])
		self.assertEqual(self.problems(rules.ARRIVAL, [row(CHAIR, 1, A, W), row(CHAIR, 1, A, D)], have), ["Ana chair: only 0 of Legs in New arrivals."])

	def test_sets_follow_the_changes(self):
		rows = [row(CHAIR, 3, A, W), row(CHAIR, 1, W, D), row(CHAIR, 1, W, A), row(rules.single("bench"), 1, A, W)]
		self.assertEqual(rules.sets_after(rows), {(KEY, W): 1, (KEY, D): 1})

	def test_only_what_is_there_moves(self):
		have, sets = {("back-a", W): 1, ("seat-r", W): 1, ("legs", W): 2}, {(KEY, W): 1}
		self.assertEqual(self.problems(rules.MOVE, [row(CHAIR, 1, W, D)], have, sets), [])
		self.assertEqual(self.problems(rules.MOVE, [row(CHAIR, 2, W, D)], have, sets), ["Ana chair: 1 in Warehouse, 2 asked."])
		self.assertEqual(self.problems(rules.MOVE, [row(rules.single("legs"), 1, W, D)], have, sets), [])
		self.assertEqual(self.problems(rules.MOVE, [row(rules.single("legs"), 2, W, D)], have, sets), ["Legs: only 1 of Legs in Warehouse."])  # the other one belongs to the chair

	def test_what_a_change_may_do(self):
		have, sets = {("back-a", W): 1, ("seat-r", W): 1, ("legs", W): 1, ("bench", W): 1}, {(KEY, W): 1}
		for kind, r in ((rules.MOVE, row(CHAIR, 1, W, W)), (rules.MOVE, row(CHAIR, 1, W, A)), (rules.UNDO, row(rules.single("bench"), 1, W, A)), (rules.ARRIVAL, row(CHAIR, 1, W, D)), (rules.MOVE, row(CHAIR, 1, W, "Shop"))):
			self.assertEqual(len(self.problems(kind, [r], have, sets)), 1, (kind, r))
		self.assertEqual(self.problems(rules.UNDO, [row(CHAIR, 1, W, A)], have, sets), [])
		self.assertEqual(self.problems(rules.OFF, [row(CHAIR, 1, W, "")], {}, sets), [])  # its parts are gone: only the list changes
		self.assertEqual(self.problems(rules.MOVE, [row(CHAIR, 0, W, D)], have, sets), ["Ana chair: how many pieces?"])

	def test_a_second_location(self):
		here, there = "Karnal · ", "Panipat · "
		have, sets = {("back-a", here + W): 1, ("seat-r", here + W): 1, ("legs", here + W): 1, ("bench", here + A): 1}, {(KEY, here + W): 1}
		ask = lambda kind, r, **states: rules.change_problems(kind, [r], have, sets, {KEY: CHAIR}, NAMES, states)
		self.assertEqual(ask(rules.MOVE, row(CHAIR, 1, here + W, here + D)), [])
		self.assertEqual(ask(rules.MOVE, row(CHAIR, 1, here + W, there + D), Karnal="Haryana", Panipat="Haryana"), [])
		for states in ({}, {"Karnal": "Haryana", "Panipat": "Delhi"}, {"Karnal": "Haryana"}):
			self.assertIn("same state", ask(rules.MOVE, row(CHAIR, 1, here + W, there + D), **states)[0])
		self.assertEqual(ask(rules.UNDO, row(CHAIR, 1, here + W, here + A)), [])
		self.assertIn("not possible", ask(rules.UNDO, row(CHAIR, 1, here + W, there + A), Karnal="Haryana", Panipat="Haryana")[0])
		bench = row(rules.single("bench"), 1, here + A, there + W)
		self.assertEqual(ask(rules.ARRIVAL, bench, Karnal="Haryana", Panipat="Haryana"), [])
		self.assertEqual(rules.sets_after([row(CHAIR, 1, here + A, here + W), row(CHAIR, 1, here + W, there + D)]), {(KEY, there + D): 1})

	def test_a_delivery_takes_the_product_along(self):
		swivel = {"modular": 0, "sections": [["back-a", "seat-r", "legs", "swivel"]]}
		made, sets = {KEY: CHAIR, rules.key_of(swivel): swivel}, {(KEY, D): 2, (rules.key_of(swivel), D): 1, (KEY, W): 1}
		gone = lambda n, *ids: {(i, D): n for i in ids}
		self.assertEqual(rules.sold(gone(1, "back-a", "seat-r", "legs"), sets, made, RECS), [(KEY, D, 1)])
		self.assertEqual(rules.sold(gone(1, "back-a", "seat-r", "legs", "swivel"), sets, made, RECS), [(rules.key_of(swivel), D, 1)])
		self.assertEqual(rules.sold({**gone(3, "back-a", "seat-r", "legs"), ("swivel", D): 1}, sets, made, RECS), [(rules.key_of(swivel), D, 1), (KEY, D, 2)])
		only = {(rules.key_of(swivel), D): 1}  # the chair is sold, its swivel stays
		self.assertEqual(rules.sold(gone(1, "back-a", "seat-r", "legs"), only, made, RECS), [(rules.key_of(swivel), D, 1)])
		self.assertEqual(rules.sold(gone(1, "seat-r"), sets, made, RECS), [])  # a part sold alone
		self.assertEqual(self.problems(rules.SOLD, [row(CHAIR, 1, D, "")], {}, {(KEY, D): 1}), [])

	def test_what_was_sent_is_checked(self):
		for wrong in (None, {}, {"sections": []}, {"sections": [["nobody"]]}, {"sections": [["back-a", "legs"]]}, {"sections": [["bench"], ["legs"]]}, {"modular": 1, "sections": [["body-1"], ["bench"]]}, {"modular": 1, "sections": [["body-1", "door-1"], ["body-2", "door-2"]]}):
			with self.assertRaises(rules.StockError):
				rules.read_made(wrong, RECS)
		self.assertEqual(rules.read_made({"sections": CHAIR["sections"]}, RECS), CHAIR)


class TestAccessories(unittest.TestCase):
	def ask(self, kind, old, new, have, sets=None, place=D, n=1):
		made = {rules.key_of(m): m for m in (old, new)}
		names = {**{i: r["name"] for i, r in RECS.items()}, **{k: k for k in made}}
		return rules.change_problems(kind, [{"key": rules.key_of(old), "made": old, "pieces": n, "from": place, "to": ""}, {"key": rules.key_of(new), "made": new, "pieces": n, "from": "", "to": place}], have, sets or {}, made, names, {}, RECS)

	def test_on_any_kind_of_product(self):
		one = lambda *ids, modular=0: {"modular": modular, "sections": [list(ids)]}
		for old, new in ((one("bench"), one("bench", "mirror")), (CHAIR, one("back-a", "seat-r", "legs", "swivel")), (one("body-1", "door-1", modular=1), one("body-1", "door-1", "tray", modular=1))):
			have, held = {(i, D): 1 for i in rules.pieces_of(new)}, lambda m: {} if rules.is_single(m) else {(rules.key_of(m), D): 1}
			self.assertEqual(self.ask(rules.FIT, old, new, have, held(old)), [], new)
			self.assertEqual(self.ask(rules.UNFIT, new, old, have, held(new)), [], new)
			self.assertEqual(rules.extras_in(new, RECS), new["sections"][0][-1:])
			self.assertEqual(rules.without(new, rules.extras_in(new, RECS)), old)
			self.assertEqual(len(self.ask(rules.UNFIT, old, new, have, held(old))), 1)  # the wrong way round
			self.assertEqual(len(self.ask(rules.FIT, old, new, {**have, (new["sections"][0][-1], D): 0}, held(old))), 1)  # it is not there

	def test_only_what_fits_and_only_once(self):
		self.assertEqual([rules.may_add(ids, i, RECS) for ids, i in ((["bench"], "mirror"), (["bench", "mirror"], "mirror"), (["bench"], "swivel"), (["back-a", "seat-r", "legs", "swivel"], "swivel"), (["back-a", "legs"], "seat-r"))],
		                 [True, False, False, False, False])
		self.assertEqual([i for i in RECS if rules.is_extra(i, RECS)], ["swivel", "mirror", "tray"])
		self.assertEqual([rules.fits_names(i, RECS) for i in ("swivel", "mirror")], [["Ana", "Bea"], ["bench" if not RECS["bench"]["product"] and not RECS["bench"]["name"] else "Bench (Red)"]])

	def test_sets_follow(self):
		new = {"modular": 0, "sections": [["back-a", "seat-r", "legs", "swivel"]]}
		rows = [row(CHAIR, 2, A, D), {"key": KEY, "made": CHAIR, "pieces": 1, "from": D, "to": ""}, {"key": rules.key_of(new), "made": new, "pieces": 1, "from": "", "to": D}]
		self.assertEqual(rules.sets_after(rows), {(KEY, D): 1, (rules.key_of(new), D): 1})


class TestInventory(unittest.TestCase):
	def lines(self, have, sets):
		rates = {k: 10 for k in have}
		return rules.inventory(have, rates, sets, {KEY: CHAIR}, RECS, {i: 20 for i in RECS}, {i: 1.8 for i in RECS})

	def test_one_line_per_product_over_its_places(self):
		have = {("back-a", W): 2, ("seat-r", W): 2, ("legs", W): 3, ("back-a", D): 1, ("seat-r", D): 1, ("legs", D): 1, ("bench", A): 5}
		lines, wrong = self.lines(have, {(KEY, W): 2, (KEY, D): 1})
		chair, legs = (next(x for x in lines if x["name"] == n) for n in ("Ana chair", "Legs"))
		self.assertEqual(({p: v["qty"] for p, v in chair["places"].items()}, chair["mrp"], chair["places"][W]["cost"], round(chair["places"][W]["gst"], 2)), ({W: 2, D: 1}, 60, 60, 10.8))
		self.assertEqual((legs["places"][W]["qty"], legs["part"], wrong, len(lines)), (1, 1, [], 2))  # goods in New arrivals are not for sale yet
		self.assertEqual([p["cost"] for p in chair["parts"]], [10, 10, 10])

	def test_a_section_says_only_what_the_products_say(self):
		one = {"s": rec("s", "Seat", kind="Modular", product="Up Sofas", category="Sofas and recliners", words={"range": "Up sofa", "section": "2 seater"})}
		self.assertEqual(rules.about_section(rules.single("s"), one), {"section": "2 seater", "section_type": "", "unit": ""})

	def test_sections_stand_under_their_category(self):
		said = [(s["ids"][0], s["section_type"], s["unit"]) for s in found({"body-1": 1, "body-2": 1, "door-1": 1, "door-2": 1})[("make", "Row")]["sections"]]
		self.assertEqual(said, [("body-1", "Wardrobes", "Main"), ("body-2", "Dressers", "Add-on")])
		made = [{"modular": 1, "sections": [[f"body-{n}", f"door-{n}"]]} for n in (2, 1)]
		have = {(i, D): 1 for m in made for i in rules.pieces_of(m)}
		lines, _wrong = rules.inventory(have, have, {(rules.key_of(m), D): 1 for m in made}, {rules.key_of(m): m for m in made}, RECS, {}, {})
		self.assertEqual([(x["range"], x["section_type"], x["unit"]) for x in lines], [("Row", "Wardrobes", "Main"), ("Row", "Dressers", "Add-on")])

	def test_range_section_and_accessory(self):
		section = {"modular": 1, "sections": [["body-1", "door-1"]]}
		have = {("body-1", D): 1, ("door-1", D): 1, ("tray", D): 2, ("bench", W): 1, ("mirror", D): 1}
		lines, _wrong = rules.inventory(have, {k: 10 for k in have}, {(rules.key_of(section), D): 1}, {rules.key_of(section): section}, RECS, {i: 20 for i in RECS}, {})
		by = {x["section"] if x["range"] else x["name"]: x for x in lines}
		self.assertEqual({n: (x["range"], x["undo"], x["fits"]) for n, x in by.items()}, {"Unit": ("Row", 1, []), "Row tray": ("Row", 0, ["Row"]), "Bench": ("", 0, []), "Bench mirror": ("", 0, ["Bench (Red)"])})
		self.assertEqual((by["Unit"]["places"][D]["add"], by["Bench"]["places"][W]["add"]), ([{"id": "tray", "name": "Row tray", "qty": 2}], []))  # the mirror lies elsewhere

	def test_a_product_whose_parts_are_gone_is_said_not_counted(self):
		lines, wrong = self.lines({("back-a", W): 1, ("seat-r", W): 2, ("legs", W): 2}, {(KEY, W): 2})
		self.assertEqual(next(x for x in lines if x["name"] == "Ana chair")["places"][W]["qty"], 1)
		self.assertEqual([(w["pieces"], w["place"]) for w in wrong], [(1, W)])
