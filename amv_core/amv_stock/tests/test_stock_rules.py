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


def found(free, recs=RECS, **more):
	return {r["name"]: r for r in rules.suggest(free, recs, **more)}


def made_in(line):
	return [(m["name"], m["pieces"]) for m in line["makes"]]


def left_in(line):
	return {p["id"]: p["left"] for p in line["parts"] if p["left"]}


class TestTwoDoors(unittest.TestCase):
	"""owner 2 Jan 2027: 198, 258 and 60 are separate items; a 258 body takes one long door, or a 198 door with a 60 door above it"""
	def setUp(self):
		door = lambda i: rec(i, f"Tall {i}", kind="Modular", product="Tall", variant=f"part: {i}", words={"doors": "Oak"})
		body = lambda i, fits, section: rec(i, f"Tall {i}", kind="Modular", product="Tall", variant=f"part: {i}", goes_with=fits, words={"section": section, "short": "45W", "body": "White"})
		self.recs = {r["id"]: r for r in (body("body", "long / low & top", "Unit"), body("dresser", "mirror + top", "Dresser"), body("short", "low", "Low unit"), *map(door, ("long", "low", "top", "mirror")))}

	def sections(self, free):
		line = rules.suggest(free, self.recs)[0]
		return sorted((m["made"]["sections"][0], m["check"]) for m in line["makes"]), left_in(line)

	def test_the_unit_and_the_dresser_each_take_a_top_door(self):
		self.assertEqual(self.sections({"body": 1, "low": 1, "top": 2, "dresser": 1, "mirror": 1}), ([(["body", "low", "top"], []), (["dresser", "mirror", "top"], [])], {}))

	def test_one_long_door_is_taken_when_the_top_door_is_not_there(self):
		self.assertEqual(self.sections({"body": 1, "low": 1, "long": 1})[0][0], (["body", "long"], []))

	def test_the_low_door_alone_does_not_close_the_body(self):
		slots = rules.slots(["body", "low"], {}, self.recs)
		self.assertEqual([(s["required"], s["chosen"]) for s in slots], [(1, "low"), (1, "")])
		with self.assertRaises(rules.parts.NotPossible):
			rules.parts.arrange(["body", "low"], self.recs)

	def test_the_same_colour_first_then_the_colour_that_is_there(self):
		door = lambda i, colour: rec(i, f"Tall {i}", colour, kind="Modular", product="Tall", variant=f"part: {i}", words={"doors": colour})
		self.recs = {"body": {**self.recs["body"], "goes_with": "low-a & top-a / low-b & top-b"}, **{f"{k}-{c}": door(f"{k}-{c}", c) for k in ("low", "top") for c in "ab"}}
		self.assertEqual(self.sections({"body": 1, "low-b": 1, "top-a": 1, "top-b": 1})[0], [(["body", "low-b", "top-b"], [])])
		self.assertEqual(self.sections({"body": 1, "low-b": 1, "top-a": 1})[0], [(["body", "low-b", "top-a"], [])])
		self.assertEqual([o["id"] for o in rules.slots(["body", "low-b", "top-b"], {"body": 1, "low-b": 1, "top-b": 1, "top-a": 1}, self.recs)[1]["options"]], ["top-a", "top-b"])

	def test_on_a_low_body_the_same_door_needs_nothing_more(self):
		self.assertEqual(len(rules.parts.arrange(["short", "low"], self.recs)), 2)
		self.assertEqual([s["label"] for s in rules.slots(["short", "low"], {}, self.recs) if s["required"] and not s["chosen"]], [])


class TestInside(unittest.TestCase):
	"""owner 2 Jan 2027: "even when full product code is available we show part codes also, at all levels" """
	FULL = {**RECS, "full": rec("full", "Ana chair", "Red", kind="Fixed", made_of="back-a + seat-r + legs", piece_codes="P1 Back\nP2"), "pair": rec("pair", "Seat pair", kind="Fixed", made_of="seat-r + seat-r + legs")}
	PRICE = {"back-a": 4094, "seat-r": 1552, "legs": 1564}

	def test_the_parts_share_what_was_paid_to_the_paisa(self):
		self.assertEqual(rules.share(3970, [4094, 1552, 1564]), [2254.25, 854.57, 861.18])
		self.assertEqual((rules.share(10, [1, 0]), rules.share(10, [])), (None, None))
		for amount in (0.01, 99.99, 12345.67):
			self.assertEqual(round(sum(rules.share(amount, [3, 3, 3])), 2), amount)

	def test_a_complete_code_shows_its_parts_and_its_pieces(self):
		got = rules.inside("full", self.FULL, self.PRICE, 3970, 714.6)
		self.assertEqual((got["pieces"], [(h["code"], h["qty"], h["cost"]) for h in got["holds"]]), ([{"code": "P1", "name": "Back"}, {"code": "P2", "name": ""}], [("C-back-a", 1, 2254.25), ("C-seat-r", 1, 854.57), ("C-legs", 1, 861.18)]))
		self.assertEqual([(h["code"], h["qty"]) for h in rules.inside("pair", self.FULL)["holds"]], [("C-seat-r", 2), ("C-legs", 1)])

	def test_without_every_price_no_cost_is_guessed(self):
		self.assertEqual([h["cost"] for h in rules.inside("full", self.FULL, {"back-a": 4094}, 3970)["holds"]], [None] * 3)
		self.assertEqual([h["cost"] for h in rules.inside("full", {k: v for k, v in self.FULL.items() if k != "legs"}, self.PRICE, 3970)["holds"]], [None] * 2)

	def test_stock_counts_the_complete_code_once(self):
		lines, _wrong = rules.inventory({("full", D): 2}, {("full", D): 3970}, {}, {}, self.FULL, {}, {"full": 0.18}, self.PRICE)
		self.assertEqual((len(lines), lines[0]["places"][D]["cost"], sum(h["cost"] for h in lines[0]["parts"][0]["holds"])), (1, 7940, 3970))
		self.assertEqual([p["code"] for p in rules.suggest({"full": 1}, self.FULL)[0]["parts"][0]["pieces"]], ["P1", "P2"])


class TestArrivals(unittest.TestCase):
	def test_every_piece_stands_there_once(self):
		for free in ({"bench": 2, "back-a": 2, "back-b": 1, "seat-r": 2, "seat-g": 1, "legs": 3, "swivel": 2}, {"back-a": 3, "back-b": 2, "seat-r": 2, "legs": 1, "tray": 1, "mirror": 2},
		             {"body-1": 2, "body-2": 1, "door-1": 1, "door-x": 1, "tray": 1}):
			rows = rules.suggest(free, RECS)
			proposed = Counter()
			for r in rows:
				for m in r["makes"]:
					proposed.update({i: q * m["pieces"] for i, q in m["needs"].items()})
				proposed.update(left_in(r))
			self.assertEqual(proposed, Counter(free))
			self.assertEqual(sum((Counter({p["id"]: p["have"] for p in r["parts"]}) for r in rows), Counter()), Counter(free))

	def test_parts_become_products_by_colour(self):
		rows = found({"back-a": 2, "back-b": 1, "seat-r": 2, "seat-g": 1, "legs": 3})
		self.assertEqual({n: (r["pieces"], r["whole"], r["makes"][0]["made"]["sections"]) for n, r in rows.items()},
		                 {"Ana chair": (2, 1, [["back-a", "seat-r", "legs"]]), "Bea chair": (1, 1, [["back-b", "seat-g", "legs"]])})

	def test_products_that_share_parts_stand_in_one_line(self):
		line = found({"back-a": 2, "back-b": 1, "seat-r": 2, "legs": 2, "bench": 1})["Chairs"]
		self.assertEqual((made_in(line), left_in(line), line["whole"]), ([("Ana chair", 2), ("Bea chair", 0)], {"back-b": 1}, 0))  # a person may make Bea instead
		self.assertEqual({p["id"]: (p.get("of"), p.get("missing")) for p in line["parts"] if p["left"]}, {"back-b": (3, ["Seat", "Legs"])})

	def test_the_person_may_take_the_other_part(self):
		free = {"back-a": 1, "seat-r": 1, "seat-g": 1, "legs": 1}
		line = found(free)["Ana chair"]
		self.assertEqual(([c["id"] for c in line["makes"][0]["choices"]["seat-r"]], left_in(line)), (["seat-r", "seat-g"], {"seat-g": 1}))
		self.assertEqual(found(free, prefer={"back-a": ["seat-g"]})["Ana chair"]["makes"][0]["made"]["sections"], [["back-a", "seat-g", "legs"]])

	def test_what_is_missing_is_said_and_every_part_can_stand_alone(self):
		line = found({"back-a": 1, "seat-r": 1})["Ana back"]
		self.assertEqual((line["makes"], left_in(line), line["parts"][0]["missing"], line["parts"][0]["of"]), ([], {"back-a": 1, "seat-r": 1}, ["Legs"], 3))
		line = found({"legs": 4})["Legs"]
		self.assertEqual((line["makes"], left_in(line), line["pieces"], line["whole"]), ([], {"legs": 4}, 4, 0))

	def test_bills_oldest_goods_first(self):
		lots = {"bench": [{"bill": "1", "order": "", "qty": 1}, {"bill": "2", "order": "", "qty": 1}]}
		self.assertEqual(found({"bench": 2}, lots=lots)["Bench"]["bills"], ["1", "2"])

	def test_modular_by_range_with_its_sections(self):
		rows = found({"body-1": 2, "body-2": 1, "door-1": 2, "door-2": 1, "tray": 1})
		self.assertEqual([(m["section"], m["section_type"], m["unit"], m["pieces"], m["sure"]) for m in rows["Row"]["makes"]], [("Unit", "Wardrobes", "Main", 2, True), ("Low unit", "Dressers", "Add-on", 1, True)])
		self.assertEqual((rows["Row"]["pieces"], rows["Row"]["whole"], rows["Row"]["modular"], rows["Row tray"]["fits"]), (3, 1, 1, ["Row"]))

	def test_two_products_of_a_modular_range_arrive_as_one(self):
		joined = {i: {**r, "brand_range": "Row", "product": "Row Dresser" if i in ("body-2", "door-2") else r["product"],
			"words": {**r["words"], "modular_range": True, **({"whole": "Row"} if i in ("body-2", "door-2") else {})}} if r["product"] == "Row" else r for i, r in RECS.items()}
		self.assertEqual({n: len(r["makes"]) for n, r in found({"body-1": 1, "body-2": 1, "door-1": 1, "door-2": 1}, joined).items()}, {"Row": 2})

	def test_an_accessory_is_a_line_of_its_own(self):
		rows = found({"bench": 2, "mirror": 1, "swivel": 1, "back-a": 1, "seat-r": 1, "legs": 1})
		self.assertEqual({n: (r["pieces"], r["whole"], r["fits"]) for n, r in rows.items()},
		                 {"Bench": (2, 1, []), "Bench mirror": (1, 1, ["Bench (Red)"]), "Ana chair": (1, 1, []), "Swivel": (1, 1, ["Ana", "Bea"])})

	def test_parts_outside_the_records_are_shown_to_check(self):
		makes = found({"body-1": 1, "body-2": 1, "door-1": 1, "door-x": 1})["Row"]["makes"]
		self.assertEqual([(m["check"], m["sure"]) for m in makes], [([], True), (["Row door x"], False)])

	def test_a_section_without_its_doors(self):
		line = found({"body-1": 1, "body-2": 1, "door-1": 1})["Row"]
		self.assertEqual((len(line["makes"]), left_in(line), [p["missing"] for p in line["parts"] if p.get("missing")], line["whole"]), (1, {"body-2": 1}, [["door 2"]], 0))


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

	def test_a_range_names_its_pieces_in_each_category(self):
		recs = {**RECS, "body-2": {**RECS["body-2"], "category": "Dressers"}, "door-2": {**RECS["door-2"], "category": "Dressers"}}
		line = rules.suggest({"body-1": 1, "door-1": 1, "body-2": 2, "door-2": 1}, recs)[0]
		self.assertEqual((line["category"], line["categories"]), ("", {"Dressers": 3, "Wardrobes": 2}))
		self.assertEqual(rules.suggest({"bench": 1}, RECS)[0]["categories"], {})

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
		self.assertEqual(self.problems(rules.MOVE, [row(CHAIR, 1, W, D), row(CHAIR, 1, W, rules.SAMPLES[0])], have, sets), ["Ana chair: 0 in Warehouse, 1 asked."])  # a split counts together
		self.assertEqual(self.problems(rules.MOVE, [row(rules.single("legs"), 1, W, D)], have, sets), [])
		self.assertEqual(self.problems(rules.MOVE, [row(rules.single("legs"), 2, W, D)], have, sets), ["Legs: only 1 of Legs in Warehouse."])  # the other one belongs to the chair

	def test_what_a_change_may_do(self):
		have, sets = {("back-a", W): 1, ("seat-r", W): 1, ("legs", W): 1, ("bench", W): 1}, {(KEY, W): 1}
		for kind, r in ((rules.MOVE, row(CHAIR, 1, W, W)), (rules.MOVE, row(CHAIR, 1, W, A)), (rules.MOVE, row(rules.single("legs"), 1, W, A)), (rules.OFF, row(rules.single("bench"), 1, W, "")), (rules.ARRIVAL, row(CHAIR, 1, W, D)), (rules.MOVE, row(CHAIR, 1, W, "Shop"))):
			self.assertEqual(len(self.problems(kind, [r], have, sets)), 1, (kind, r))
		self.assertEqual(self.problems(rules.OFF, [row(CHAIR, 1, W, "")], {}, sets), [])  # its parts are gone: only the list changes
		self.assertEqual(self.problems(rules.MOVE, [row(CHAIR, 0, W, D)], have, sets), ["Ana chair: enter a valid quantity."])

	def test_a_second_location(self):
		here, there = "Karnal · ", "Panipat · "
		have, sets = {("back-a", here + W): 1, ("seat-r", here + W): 1, ("legs", here + W): 1, ("bench", here + A): 1}, {(KEY, here + W): 1}
		ask = lambda kind, r, **states: rules.change_problems(kind, [r], have, sets, {KEY: CHAIR}, NAMES, states)
		self.assertEqual(ask(rules.MOVE, row(CHAIR, 1, here + W, here + D)), [])
		self.assertEqual(ask(rules.MOVE, row(CHAIR, 1, here + W, there + D), Karnal="Haryana", Panipat="Haryana"), [])
		for states in ({}, {"Karnal": "Haryana", "Panipat": "Delhi"}, {"Karnal": "Haryana"}):
			self.assertIn("same state", ask(rules.MOVE, row(CHAIR, 1, here + W, there + D), **states)[0])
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


class TestParts(unittest.TestCase):
	"""Inventory, button Change: other parts, an accessory, a product made later, a product taken apart."""
	one = staticmethod(lambda *ids, modular=0: {"modular": modular, "sections": [list(ids)]})

	def ask(self, old, new, have, sets=None, n=1, recs=RECS):
		made = {rules.key_of(m): m for m in (old, new)}
		names = {**{i: r["name"] for i, r in recs.items()}, **{k: k for k in made}}
		return rules.change_problems(rules.CHANGED, [{"key": rules.key_of(old), "made": old, "pieces": n, "from": D, "to": ""}, {"key": rules.key_of(new), "made": new, "pieces": n, "from": "", "to": D}], have, sets or {}, made, names, {}, recs)

	def test_on_any_kind_of_product(self):
		one, held = self.one, lambda m: {} if rules.is_single(m) else {(rules.key_of(m), D): 1}
		for old, new in ((one("bench"), one("bench", "mirror")), (CHAIR, one("back-a", "seat-r", "legs", "swivel")), (one("body-1", "door-1", modular=1), one("body-1", "door-1", "tray", modular=1)),
		                 (one("back-a"), CHAIR), (one("body-1"), one("body-1", "door-1", modular=1)), (CHAIR, one("back-a", "seat-g", "legs")), (CHAIR, one("back-b", "seat-r", "legs"))):
			have = {(i, D): 1 for m in (old, new) for i in rules.pieces_of(m)}
			self.assertEqual(self.ask(old, new, have, held(old)), [], new)
			self.assertEqual(self.ask(new, old, have, held(new)), [], old)
			if len(rules.pieces_of(new) - rules.pieces_of(old)):
				gone = next(iter(rules.pieces_of(new) - rules.pieces_of(old)))
				self.assertEqual(len(self.ask(old, new, {**have, (gone, D): 0}, held(old))), 1)  # it is not there

	def test_a_part_of_another_product_is_not_free(self):
		chair = {"back-a": 2, "seat-r": 1, "legs": 1}
		self.assertEqual(len(self.ask(self.one("back-a"), CHAIR, {(i, D): n for i, n in chair.items()}, {(KEY, D): 1})), 2)  # seat and legs stand in the other chair

	def test_what_does_not_go_together(self):
		have = {(i, D): 5 for i in RECS}
		section = self.one("body-1", "door-1", modular=1)
		self.assertIn("do not go together", self.ask(section, self.one("body-1", "door-2", modular=1), have, {(rules.key_of(section), D): 1})[0])
		self.assertIn("nothing is changed", self.ask(CHAIR, CHAIR, have, {(KEY, D): 1})[0])
		self.assertIn("2 asked", self.ask(CHAIR, self.one("back-b", "seat-r", "legs"), have, {(KEY, D): 1}, n=2)[0])

	def test_the_window_offers_what_fits_and_is_there(self):
		page = rules.choose_parts(CHAIR, None, {"back-b": 2, "seat-g": 1, "swivel": 1, "bench": 4, "mirror": 1}, RECS)
		self.assertEqual([o["id"] for o in page["main"]["options"]], ["back-a", "back-b"])
		self.assertEqual([(s["label"], s["required"], s["chosen"], [(o["id"], o["here"]) for o in s["options"]]) for s in page["slots"]],
		                 [("Seat", 1, "seat-r", [("seat-r", 0), ("seat-g", 1)]), ("Legs", 1, "legs", [("legs", 0)]), ("Swivel", 0, "", [("swivel", 1)])])
		self.assertEqual((page["same"], page["missing"]), (1, []))
		page = rules.choose_parts(CHAIR, ["back-b", "seat-g", "legs", "swivel"], {"back-b": 2, "seat-g": 1, "swivel": 1}, RECS)
		self.assertEqual((page["name"], page["made"]["sections"], page["same"]), ("Bea chair with swivel", [["back-b", "seat-g", "legs", "swivel"]], 0))

	def test_without_a_compulsory_part_all_are_single(self):
		page = rules.choose_parts(CHAIR, ["back-a", "legs"], {}, RECS)
		self.assertEqual((page["missing"], page["made"]), (["Seat"], rules.single("back-a")))
		self.assertEqual([(o["id"], o["here"]) for o in page["slots"][0]["options"]], [("seat-r", 1)])  # what it held may be chosen again
		page = rules.choose_parts(CHAIR, ["back-b", "seat-r", "legs"], {"back-b": 1}, RECS)
		self.assertEqual([(o["id"], o["here"]) for o in page["main"]["options"]], [("back-b", 0), ("back-a", 1)])

	def test_a_move_may_take_a_product_apart(self):
		have, sets = {("back-a", D): 2, ("seat-r", D): 2, ("legs", D): 2}, {(KEY, D): 2}
		ask = lambda *rows: rules.change_problems(rules.MOVE, list(rows), have, sets, {KEY: CHAIR}, {**{i: r["name"] for i, r in RECS.items()}, KEY: "Ana chair"}, {}, RECS)
		gone, body = {"key": KEY, "made": CHAIR, "pieces": 1, "from": D, "to": ""}, row(rules.single("back-a"), 1, D, W)
		self.assertEqual(ask(row(CHAIR, 1, D, W), gone, body), [])
		self.assertEqual(rules.sets_after([row(CHAIR, 1, D, W), gone, body], sets), {(KEY, W): 1})
		self.assertEqual(len(ask(body)), 1)  # not without taking one apart
		self.assertEqual(len(ask(gone, {**body, "pieces": 2})), 1)
		self.assertEqual(ask(row(CHAIR, 2, D, W), gone), ["Ana chair: 0 in Display, 1 asked."])
		self.assertIn("not possible", ask({**body, "to": ""})[0])

	def make(self, free, made=CHAIR, n=1, source=W, target=D, sets=None):
		rows = [{**r, "key": rules.key_of(r["made"])} for r in rules.making(made, n, source, target, rules.unbound(free, sets or {}, {KEY: CHAIR}))]
		names = {**{i: r["name"] for i, r in RECS.items()}, **{r["key"]: "Chair" for r in rows if not r["from"]}}
		return rows, rules.change_problems(rules.MADE, rows, free, sets or {}, {KEY: CHAIR, **{r["key"]: r["made"] for r in rows}}, names, {}, RECS)

	def test_made_complete_from_parts_in_several_places(self):
		rows, bad = self.make({("back-a", W): 2, ("seat-r", D): 1, ("seat-r", W): 1, ("legs", A): 2}, n=2)
		self.assertEqual((bad, [(r["key"], r["pieces"], r["from"], r["to"]) for r in rows]),
		                 ([], [("back-a", 2, W, D), ("seat-r", 1, D, D), ("seat-r", 1, W, D), ("legs", 2, A, D), (KEY, 2, "", D)]))
		self.assertEqual(rules.sets_after(rows), {(KEY, D): 2})
		section = self.one("body-1", "door-1", modular=1)
		self.assertEqual(self.make({("body-1", W): 1, ("door-1", W): 1}, section)[1], [])

	def test_made_complete_refuses(self):
		have = {("back-a", W): 2, ("seat-r", W): 1, ("legs", W): 1}
		self.assertEqual(self.make(have, n=2)[1], ["Chair: only 1 of Seat (Red) in Warehouse.", "Chair: only 1 of Legs in Warehouse."])
		self.assertEqual(len(self.make(have, sets={(KEY, W): 1})[1]), 2)  # seat and legs stand in the other chair
		self.assertIn("do not make it complete", self.make({("back-a", W): 1, ("legs", W): 1}, self.one("back-a", "legs"))[1][0])
		rows = self.make(have)[0]
		self.assertIn("do not make it complete", rules.change_problems(rules.MADE, rows[1:], have, {}, {}, {KEY: "Chair"}, {}, RECS)[0])

	def test_made_later_from_single_parts(self):
		page = rules.choose_parts(rules.single("back-a"), None, {"seat-r": 1}, RECS)
		self.assertEqual(([(s["label"], len(s["options"])) for s in page["slots"]], page["missing"], [o["id"] for o in page["main"]["options"]]), ([("Seat", 1), ("Legs", 0)], ["Seat", "Legs"], ["back-a"]))
		page = rules.choose_parts(rules.single("bench"), ["bench", "mirror"], {"mirror": 1}, RECS)
		self.assertEqual((page["name"], [s["required"] for s in page["slots"]]), ("Bench with mirror", [0]))

	def test_a_section_whose_part_is_outside_the_records(self):
		odd = self.one("body-2", "door-2", "door-x", modular=1)
		page = rules.choose_parts(odd, None, {}, RECS)
		self.assertEqual(([s["chosen"] for s in page["slots"] if s.get("check")], page["same"]), (["door-x"], 1))
		self.assertEqual(rules.choose_parts(odd, ["body-2", "door-2"], {}, RECS)["made"], self.one("body-2", "door-2", modular=1))
		odd = self.one("body-2", "door-x", modular=1)  # the odd part stands for the compulsory one: nothing is called missing
		page = rules.choose_parts(odd, None, {}, RECS)
		self.assertEqual((page["missing"], page["same"], page["made"]), ([], 1, odd))

	def test_what_is_an_accessory(self):
		self.assertEqual([i for i in RECS if rules.is_extra(i, RECS)], ["swivel", "mirror", "tray"])
		self.assertEqual([rules.fits_names(i, RECS) for i in ("swivel", "mirror")], [["Ana", "Bea"], ["Bench (Red)"]])
		new = self.one("back-a", "seat-r", "legs", "swivel")
		self.assertEqual((rules.extras_in(new, RECS), rules.without(new, ["swivel"])), (["swivel"], CHAIR))

	def test_sets_follow(self):
		new = self.one("back-a", "seat-r", "legs", "swivel")
		rows = [row(CHAIR, 2, A, D), {"key": KEY, "made": CHAIR, "pieces": 1, "from": D, "to": ""}, {"key": rules.key_of(new), "made": new, "pieces": 1, "from": "", "to": D}]
		self.assertEqual(rules.sets_after(rows), {(KEY, D): 1, (rules.key_of(new), D): 1})


SWIVEL = {"modular": 0, "sections": [["back-a", "seat-r", "legs", "swivel"]]}


class TestMove(unittest.TestCase):
	"""Inventory, button Move: now and new (owner 2 Jan 2027: every part has its place again before it is moved)."""
	HAVE = {**{(i, W): 5 for i in ("back-a", "seat-r", "legs")}, **{(i, D): 1 for i in ("back-a", "seat-r", "legs")}, ("swivel", W): 2, ("bench", W): 4, ("back-b", W): 1}
	SETS = {(KEY, W): 5, (KEY, D): 1}
	MADE_OF = {KEY: CHAIR, rules.key_of(SWIVEL): SWIVEL}

	def view(self, *asked, have=None, sets=None):
		return rules.move_view(list(asked), have or self.HAVE, self.SETS if sets is None else sets, self.MADE_OF, RECS, rules.PLACES)

	def steps(self, before, after, have=None, sets=None):
		side = lambda rows: [{"made": made, "at": at} for made, at in rows]
		rows = [{**r, "key": rules.key_of(r["made"])} for r in rules.arranging(side(before), side(after), rules.PLACES)]
		made = {**self.MADE_OF, **{r["key"]: r["made"] for r in rows}}
		names = {**{i: r["name"] for i, r in RECS.items()}, **{k: rules.describe(m, RECS)["name"] for k, m in made.items()}}
		have, sets = have or self.HAVE, self.SETS if sets is None else sets
		return rows, rules.change_problems(rules.MOVE, rows, have, sets, made, names, {}, RECS)

	def test_only_what_belongs_to_it_and_can_be_made(self):
		page = self.view(CHAIR)
		self.assertEqual([(x["key"], x["at"]) for x in page["now"]], [(KEY, {W: 5, D: 1}), ("swivel", {W: 2})])  # no bench, no Bea back
		self.assertEqual([page["things"][k]["name"] for k in page["options"]], ["Ana chair", "Ana chair with swivel", "Ana back", "Legs", "Seat", "Swivel"])
		self.assertEqual((page["places"], [(p["id"], p["code"], p["qty"]) for p in page["things"][KEY]["parts"]]), ([W, D], [("back-a", "C-back-a", 1), ("seat-r", "C-seat-r", 1), ("legs", "C-legs", 1)]))

	def test_a_product_of_one_code_has_only_itself(self):
		page = self.view(rules.single("bench"), have={("bench", W): 4, ("legs", W): 1}, sets={})
		self.assertEqual((page["options"], len(page["now"])), (["bench"], 1))
		page = self.view(rules.single("bench"), have={("bench", rules.SAMPLES[1]): 1, ("mirror", W): 1}, sets={})
		self.assertEqual(([page["things"][k]["name"] for k in page["options"]], page["places"]), (["Bench", "Bench with mirror", "Bench mirror"], list(rules.PLACES)))

	def test_a_part_finds_the_products_it_completes(self):
		have = {("back-a", W): 1, ("back-b", D): 1, ("seat-g", W): 1, ("legs", D): 1}
		page = self.view(rules.single("seat-g"), have=have, sets={})
		self.assertEqual({page["things"][k]["name"] for k in page["options"] if not page["things"][k]["part"]}, {"Ana chair", "Bea chair"})
		self.assertEqual(len(self.view(rules.single("back-a"), have={("back-a", W): 1}, sets={})["options"]), 1)  # nothing complete without its seat

	def test_the_sections_of_a_range(self):
		one, two = ({"modular": 1, "sections": [[f"body-{n}", f"door-{n}"]]} for n in (1, 2))
		have = {(i, W): 1 for i in ("body-1", "door-1", "body-2", "door-2", "tray")}
		page = rules.move_view([one, two], have, {(rules.key_of(one), W): 1, (rules.key_of(two), W): 1}, {rules.key_of(m): m for m in (one, two)}, RECS, rules.PLACES)
		self.assertEqual([page["things"][k]["name"] for k in page["options"] if not page["things"][k]["part"]][:2], ["Row wardrobe, low unit", "Row wardrobe, unit"])
		self.assertEqual(len([k for k in page["options"] if page["things"][k]["set"]]), 3)  # also the unit with its tray

	def test_everything_in_one_go(self):
		"""2 chairs get a swivel in Display, one is taken apart: its back to Display, its seat and legs stay"""
		rows, bad = self.steps([(CHAIR, {W: 5, D: 1}), (rules.single("swivel"), {W: 2})],
		                       [(CHAIR, {W: 2, D: 1}), (SWIVEL, {D: 2}), (rules.single("back-a"), {D: 1}), (rules.single("seat-r"), {W: 1}), (rules.single("legs"), {W: 1})])
		self.assertEqual(bad, [])
		self.assertEqual([(r["key"], r["pieces"], r["from"], r["to"]) for r in rows],
		                 [(KEY, 3, W, ""), ("back-a", 3, W, D), ("seat-r", 2, W, D), ("legs", 2, W, D), ("swivel", 2, W, D), (rules.key_of(SWIVEL), 2, "", D)])
		self.assertEqual(rules.sets_after(rows, self.SETS), {(KEY, W): 2, (KEY, D): 1, (rules.key_of(SWIVEL), D): 2})
		self.assertEqual(rules.pieces_changed(rules.MOVE, rows), 3)  # 2 chairs and a back

	def test_a_plain_move_is_one_step(self):
		rows, bad = self.steps([(CHAIR, {W: 5, D: 1})], [(CHAIR, {W: 4, D: 2})])
		self.assertEqual((bad, [(r["pieces"], r["from"], r["to"]) for r in rows]), ([], [(1, W, D)]))

	def test_put_together_and_taken_apart_in_its_place(self):
		rows, bad = self.steps([(CHAIR, {W: 5}), (rules.single("swivel"), {W: 2})], [(CHAIR, {W: 4}), (SWIVEL, {W: 1}), (rules.single("swivel"), {W: 1})])
		self.assertEqual((bad, [(r["from"], r["to"]) for r in rows]), ([], [(W, ""), ("", W)]))
		rows, bad = self.steps([(CHAIR, {D: 1})], [(rules.single(i), {D: 1}) for i in ("back-a", "seat-r", "legs")])
		self.assertEqual((bad, len(rows)), ([], 1))

	def test_what_is_refused(self):
		for after in ([(CHAIR, {W: 4})], [(CHAIR, {W: 6, D: 1})], [(CHAIR, {W: 5, D: 1})], [(CHAIR, {W: 5, "Shop": 1})], [(CHAIR, {W: 5, A: 1})], [(CHAIR, {W: 7, D: -1})], [("no", {W: 6})]):
			with self.assertRaises(rules.StockError):
				self.steps([(CHAIR, {W: 5, D: 1})], after)
		bare = {"modular": 0, "sections": [["back-a", "legs"]]}
		with self.assertRaises(rules.StockError):
			self.steps([(CHAIR, {W: 1})], [(bare, {W: 1}), (rules.single("seat-r"), {W: 1})])
		rows = [{"key": KEY, "made": CHAIR, "pieces": 1, "from": "", "to": D}]  # out of nothing
		self.assertEqual(len(rules.change_problems(rules.MOVE, rows, {}, {}, {KEY: CHAIR}, NAMES, {}, RECS)), 3)
		side = lambda w, d: [{"made": CHAIR, "at": {W: w, D: d}}]  # somebody was quicker while the window was open
		rules.check_now(side(5, 1), side(4, 2), self.HAVE, self.SETS, self.MADE_OF, rules.PLACES)
		with self.assertRaisesRegex(rules.StockError, "changed while"):
			rules.check_now(side(4, 2), side(3, 3), self.HAVE, self.SETS, self.MADE_OF, rules.PLACES)
		_rows, bad = self.steps([(CHAIR, {W: 5})], [(CHAIR, {W: 4, D: 1})], sets={(KEY, W): 0})
		self.assertEqual(len(bad), 1)


class TestSamples(unittest.TestCase):
	S = rules.SAMPLES[1]

	def test_the_sample_places_are_offered(self):
		page = rules.move_view([CHAIR], TestMove.HAVE, TestMove.SETS, TestMove.MADE_OF, RECS, rules.PLACES, {"back-a": 10, "legs": 5})
		self.assertEqual((page["places"], page["every"], "seat-r" in page["unpriced"], "legs" in page["unpriced"]), ([W, D], list(rules.PLACES), True, False))

	def test_back_to_sale_only_with_an_mrp(self):
		side = lambda place: [{"made": CHAIR, "at": {place: 1}}]
		whole = {"back-a": 10, "seat-r": 10, "legs": 5}
		self.assertIsNone(rules.check_sale(side(self.S), side(W), rules.PLACES, whole, RECS))
		for a, b in ((W, self.S), (W, D), (self.S, rules.SAMPLES[0])):  # no MRP needed to become a sample or to move among the same kind
			self.assertIsNone(rules.check_sale(side(a), side(b), rules.PLACES, {}, RECS))
		with self.assertRaisesRegex(rules.StockError, "MRP missing in AMV Products: Seat"):
			rules.check_sale(side(self.S), side(D), rules.PLACES, {**whole, "seat-r": 0}, RECS)


class TestPlace(unittest.TestCase):
	def test_what_came_and_what_it_can_become(self):
		view = rules.place_view([(CHAIR, 2)], {"back-a": 2, "seat-r": 2, "legs": 3}, RECS, rules.PLACES)
		self.assertEqual((view["start"], view["free"], view["places"]), ([[KEY, 2], ["legs", 1]], {"back-a": 2, "seat-r": 2, "legs": 3}, list(rules.PLACES)))
		self.assertEqual((view["options"][0], set(view["options"]) >= {"back-a", "seat-r", "legs"}), (KEY, True))

	def test_a_part_alone(self):
		view = rules.place_view([], {"legs": 4}, RECS, rules.PLACES)
		self.assertEqual((view["start"], view["options"]), ([["legs", 4]], ["legs"]))

	def test_a_part_that_brings_its_own_part_starts_no_product(self):
		recs = {**RECS, "bar": rec("bar", "Bar", variant="part: Bar", needs="tap", words={"inside": "table"}), "tap": rec("tap", "Tap", variant="part: Tap")}
		self.assertEqual(set(rules.place_view([], {"bar": 1, "tap": 1}, recs, rules.PLACES)["options"]), {"bar", "tap"})
		view = rules.move_view([rules.single("bar")], {("bar", W): 1, ("tap", W): 1}, {}, {}, recs, rules.PLACES)
		self.assertEqual(set(view["things"]), {"bar"})


class TestUnassigned(unittest.TestCase):
	def test_it_is_counted_as_products_and_parts(self):
		rows = [{**r, "at": rules.NEW_ARRIVALS} for r in rules.suggest({"back-a": 2, "seat-r": 2, "legs": 3}, RECS)]
		lines = rules.unassigned(rows, {(i, rules.NEW_ARRIVALS): 100 for i in ("back-a", "seat-r", "legs")}, RECS, {"back-a": .18, "seat-r": .18, "legs": .18})
		self.assertEqual({x["key"]: x["places"][rules.NEW_ARRIVALS]["qty"] for x in lines}, {KEY: 2, "legs": 1})
		self.assertEqual((sum(v["cost"] for x in lines for v in x["places"].values()), round(sum(v["gst"] for x in lines for v in x["places"].values()), 2)), (700, 126))
		self.assertEqual(rules.unassigned([], {}, RECS, {}), [])


class TestInventory(unittest.TestCase):
	def lines(self, have, sets):
		rates = {k: 10 for k in have}
		return rules.inventory(have, rates, sets, {KEY: CHAIR}, RECS, {i: 20 for i in RECS}, {i: 0.18 for i in RECS})

	def test_gst_follows_the_cost_of_what_is_there_now(self):
		bought = [("legs", 6, 12000, 2160), ("legs", 3, 6900, 828), ("seat-r", 2, 0, 0)]  # the older goods with 18 %, the newer with 12 %
		self.assertEqual({i: round(v, 4) for i, v in rules.gst_share(bought, {"legs": 3}).items()}, {"legs": 0.12, "seat-r": 0})  # the first 6 are sold
		self.assertEqual(round(rules.gst_share(bought, {"legs": 9})["legs"], 4), round(2988 / 18900, 4))
		self.assertEqual(rules.gst_share(bought, {})["legs"], 0.12)
		lines, _wrong = rules.inventory({("legs", W): 1, ("legs", D): 2}, {("legs", W): 2300, ("legs", D): 2000}, {}, {}, RECS, {}, {"legs": 0.18})
		self.assertEqual({p: round(v["gst"], 2) for p, v in lines[0]["places"].items()}, {W: 414, D: 720})  # each place with its own average cost

	def test_one_line_per_product_over_its_places(self):
		have = {("back-a", W): 2, ("seat-r", W): 2, ("legs", W): 3, ("back-a", D): 1, ("seat-r", D): 1, ("legs", D): 1, ("bench", A): 5}
		lines, wrong = self.lines(have, {(KEY, W): 2, (KEY, D): 1})
		chair, legs = (next(x for x in lines if x["name"] == n) for n in ("Ana chair", "Legs"))
		self.assertEqual(({p: v["qty"] for p, v in chair["places"].items()}, chair["mrp"], chair["places"][W]["cost"], round(chair["places"][W]["gst"], 2)), ({W: 2, D: 1}, 60, 60, 10.8))
		self.assertEqual((legs["places"][W]["qty"], legs["part"], wrong, len(lines)), (1, 1, [], 2))  # goods in New arrivals are not for sale yet
		self.assertEqual([p["cost"] for p in chair["parts"]], [10, 10, 10])

	def test_a_section_says_only_what_the_products_say(self):
		one = {"s": rec("s", "Seat", kind="Modular", product="Up Sofas", category="Sofas and recliners", words={"range": "Up sofa", "section": "2 seater"})}
		self.assertEqual(rules.about_section(rules.single("s"), one), {"section": "2 seater", "full": "Up sofa, 2 seater", "section_type": "", "unit": ""})

	def test_what_else_an_item_is_stands_apart_from_its_name(self):
		said = lambda i, name: tuple(rules._tagged(rules.single(i), RECS, name).values())
		self.assertEqual([said("bench", "Bench (long)"), said("legs", "Legs"), said("legs", "Legs (replacement part)"), said("mirror", "Mirror (bought separately)")],
		                 [("Bench (long)", ""), ("Legs", "Part"), ("Legs", "Replacement part"), ("Mirror", "Accessory, bought separately")])
		self.assertEqual(rules._tagged({"modular": 1, "sections": [["body-2", "door-2"]]}, RECS, "Row, low unit"), {"name": "Row, low unit", "tag": "Add-on"})

	def test_a_section_has_its_full_name(self):
		for product, words, section, full in (("Row X3 Dresser", {"whole": "Row X3"}, "Dresser 1, 45W", "Row X3 Dresser 1, 45W"), ("Row X3", {"range": "Row X3 wardrobe"}, "Hinged door unit, 45W", "Row X3 wardrobe, hinged door unit, 45W"),
		                                      ("Up Sofas", {"range": "Up sofa"}, "LH arm", "Up sofa, LH arm"), ("Row", {}, "Unit", "Row, unit"), ("Dresser", {}, "Dresser 1", "Dresser, dresser 1")):
			self.assertEqual(rules._full_name({"name": "", "colour": "", "product": product, "words": words}, section), full)
		self.assertEqual(rules._full_name({"name": "Up sofa, connector", "colour": "", "product": "Up Sofas", "words": {}}, "Connector"), "Up sofa, connector")

	def test_sections_stand_under_their_category(self):
		made = [{"modular": 1, "sections": [[f"body-{n}", f"door-{n}"]]} for n in (2, 1)]
		have = {(i, D): 1 for m in made for i in rules.pieces_of(m)}
		lines, _wrong = rules.inventory(have, have, {(rules.key_of(m), D): 1 for m in made}, {rules.key_of(m): m for m in made}, RECS, {}, {})
		self.assertEqual([(x["range"], x["section_type"], x["unit"]) for x in lines], [("Row", "Wardrobes", "Main"), ("Row", "Dressers", "Add-on")])

	def test_range_section_and_accessory(self):
		section = {"modular": 1, "sections": [["body-1", "door-1"]]}
		have = {("body-1", D): 1, ("door-1", D): 1, ("tray", D): 2, ("bench", W): 1, ("mirror", D): 1}
		lines, _wrong = rules.inventory(have, {k: 10 for k in have}, {(rules.key_of(section), D): 1}, {rules.key_of(section): section}, RECS, {i: 20 for i in RECS}, {})
		by = {x["section"] if x["range"] else x["name"]: x for x in lines}
		self.assertEqual({n: (x["range"], x["part"], x["fits"], x["change"], x["of"]) for n, x in by.items()}, {"Unit": ("Row", 0, [], 1, 2), "Row tray": ("", 1, ["Row"], 0, 1), "Bench": ("", 0, [], 1, 1), "Bench mirror": ("", 1, ["Bench (Red)"], 0, 1)})
		self.assertEqual([x["part"] for x in lines], [0, 0, 1, 1])  # products first, then parts and accessories

	def test_a_part_word_that_is_only_the_range_names_the_choices(self):
		recs = {i: {**RECS["legs"], "id": i, "product": "", "variant": v} for i, v in (("q", "Nova quad legs"), ("s", "Nova star legs, 4"))}
		recs["b"] = {**RECS["back-a"], "id": "b", "product": "Nova Ana"}
		self.assertEqual(rules._step_label({"options": ["q", "s"]}, recs, "b"), "quad legs / star legs")
		self.assertEqual(rules._step_label({"options": ["q"]}, recs, "b"), "Nova quad legs")

	def test_a_single_part_says_what_it_lacks(self):
		lines, _wrong = self.lines({("back-a", W): 1, ("seat-r", D): 1}, {})
		self.assertEqual({x["name"]: (x["part"], x["missing"], x["of"], x["change"]) for x in lines}, {"Ana back": (1, ["Seat", "Legs"], 3, 1), "Seat": (1, [], 1, 0)})

	def test_a_product_whose_parts_are_gone_is_said_not_counted(self):
		lines, wrong = self.lines({("back-a", W): 1, ("seat-r", W): 2, ("legs", W): 2}, {(KEY, W): 2})
		self.assertEqual(next(x for x in lines if x["name"] == "Ana chair")["places"][W]["qty"], 1)
		self.assertEqual([(w["pieces"], w["place"]) for w in wrong], [(1, W)])
