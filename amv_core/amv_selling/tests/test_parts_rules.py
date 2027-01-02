"""Products put together: the rules and the printed rows without a database (they also run on a PC). Made-up products."""

import unittest

from amv_core.amv_selling import parts_rules as rules
from amv_core.amv_selling.quotation_rows import arrange_rows

NotPossible = rules.NotPossible


def rec(id_, name, variant="", **more):
	return {"id": id_, "name": name, "variant": variant, "colour": "", "kind": "With parts", "product": "Sample", **more}


RECS = {r["id"]: r for r in (
	rec("BED", "Sample bed (Oak)", "bed", needs="L1 / L2", size="200 x 150 x 90", colour="Oak", quote_name="Sample bed with lift-up storage",
	    words={"note": "tables sold separately"}),
	rec("L1", "Gas lift, 100 kg", "part: Gas lift, 100 kg"),
	rec("L2", "Gas lift, 150 kg", "part: Gas lift, 150 kg"),
	rec("HEAD", "Sample headboard", "part: headboard", goes_with="BASE / BOX + TAIL", quote_name="Sample {length} bed with {storage}"),
	rec("BASE", "Lift-up base", "part: base lift-up", needs="L1 / L2", words={"length": "72\"", "storage": "lift-up storage"}),
	rec("BOX", "Box base", "part: base box", words={"length": "78\"", "storage": "box storage"}),
	rec("TAIL", "Tailboard", "part: tailboard"),
	rec("DRAWER", "Under drawer", "part: under drawer", accessory_for="BED", words={"with": "under drawer"}),
	rec("OLD", "Old table", "table", note="colour to be confirmed; not quoted until the brand confirms"),
	rec("B2", "2-door body (Oak)", "part: 2-door body", colour="Oak", goes_with="D2 / D2G", optional="TOP",
	    words={"section": "2-door wardrobe", "short": "2-door", "body": "Oak", "w": 90, "d": 60, "h": 200, "part": "Body (Oak)"}),
	rec("D2", "2-door doors (White)", "part: 2-door doors", colour="White", words={"doors": "White"}),
	rec("D2G", "2-door doors (Grey)", "part: 2-door doors", colour="Grey", words={"doors": "Grey"}),
	rec("TOP", "Top unit (Oak)", "part: top unit", colour="Oak", words={"on_top": True, "w": 90, "d": 60, "h": 60, "short": "top unit"}),
)}


def ids(*names, **more):
	return [i for i, _role in rules.arrange(list(names), RECS, [RECS["DRAWER"]], **more)]


class TestWhatFits(unittest.TestCase):
	def test_links(self):
		self.assertEqual(rules.split_links("A / B + C"), [["A", "B"], ["C"]])
		self.assertEqual(rules.split_links(None), [])

	def test_a_compulsory_part_cannot_be_left_out(self):
		self.assertEqual(ids("BED", "L2"), ["BED", "L2"])
		for names in (["BED"], ["HEAD", "BASE", "TAIL"], ["HEAD", "BOX"], ["B2"]):
			with self.assertRaises(NotPossible):
				ids(*names)

	def test_a_chosen_part_brings_its_own(self):
		self.assertEqual(ids("HEAD", "TAIL", "BASE", "L1"), ["HEAD", "BASE", "L1", "TAIL"])
		self.assertEqual(ids("HEAD", "BOX", "TAIL"), ["HEAD", "BOX", "TAIL"])

	def test_the_door_above_may_have_another_colour(self):
		door = lambda i, colour: rec(i, "Tall door", "part: door", colour=colour)
		recs = {r["id"]: r for r in (rec("BODY", "Tall body", "part: body", goes_with="LONG / LOW-A & TOP-A / LOW-B & TOP-B"), door("LONG", "A"), *(door(f"{k}-{c}", c) for k in ("LOW", "TOP") for c in "AB"))}
		step = rules.steps(recs["BODY"])[0]
		self.assertEqual([(s["options"], s["usual"]) for s in rules.brought(step, "LOW-B")], [(["TOP-A", "TOP-B"], "TOP-B")])
		self.assertEqual(rules.brought(step, "LONG"), [])
		for top in ("TOP-A", "TOP-B"):
			self.assertEqual([i for i, _role in rules.arrange(["BODY", "LOW-A", top], recs)], ["BODY", "LOW-A", top])
		for wrong in (["BODY", "LOW-A"], ["BODY", "LONG", "TOP-A"], ["BODY", "LOW-A", "TOP-A", "TOP-B"]):
			with self.assertRaises(NotPossible):
				rules.arrange(wrong, recs)

	def test_one_body_with_doors_in_two_colours_names_both(self):
		recs = {i: {"words": w} for i, w in (("B", {"body": "White"}), ("C", {"body": "White"}), ("L", {"doors": "Oak"}), ("T", {"doors": "Red"}))}
		say = lambda *names: rules.colours([(i, "Part") for i in names], recs)
		self.assertEqual((say("B", "L", "T"), say("B", "L"), say("B", "L", "C", "T")), ("Oak and Red doors, White body", "Oak doors, White body", ""))

	def test_what_does_not_fit_is_refused(self):
		for names in (["BED", "L1", "L2"], ["BED", "L1", "D2"], ["HEAD", "BOX", "TAIL", "L1"]):
			with self.assertRaises(NotPossible):
				ids(*names)

	def test_a_loose_part_is_no_product(self):
		with self.assertRaises(NotPossible):
			ids("L1")
		self.assertEqual(ids("L1", alone=True), ["L1"])  # as a section of a modular product
		self.assertEqual(ids("DRAWER"), ["DRAWER"])  # an accessory may be sold alone
		bar = rec("BAR", "Length bar", "part: length bar", goes_with="LEGS")
		self.assertEqual((rules.is_loose(bar), rules.is_loose({**bar, "words": {"inside": True}})), (False, True))

	def test_an_accessory_stands_last(self):
		self.assertEqual(rules.arrange(["BED", "DRAWER", "L1"], RECS, [RECS["DRAWER"]]), [("BED", "Main"), ("L1", "Part"), ("DRAWER", "Accessory")])

	def test_a_product_not_confirmed_may_be_quoted(self):
		self.assertEqual(ids("OLD"), ["OLD"])  # its price stays off the customer's paper, and an order waits (order_stop.py)


class TestNames(unittest.TestCase):
	def name(self, *names):
		return rules.set_name(rules.arrange(list(names), RECS, [RECS["DRAWER"]]), RECS)

	def test_full_name(self):
		self.assertEqual(self.name("BED", "L1"), ("Sample bed with lift-up storage", True))
		self.assertEqual(self.name("HEAD", "BASE", "L1", "TAIL"), ('Sample 72" bed with lift-up storage', True))
		self.assertEqual(self.name("BED", "L1", "DRAWER")[0], "Sample bed with lift-up storage and under drawer")

	def test_without_words_the_name_asks_for_a_look(self):
		self.assertEqual(self.name("B2", "D2"), ("2-door body (Oak) + 2-door doors (White)", False))

	def test_small_lines(self):
		self.assertEqual(rules.set_info(rules.arrange(["BED", "L1"], RECS), RECS), ["Oak", "200W x 150D, 90H", "tables sold separately"])
		self.assertEqual(rules.size_words("W 25 x D 85"), "W 25 x D 85")
		self.assertEqual(rules.size_words("76 x 76.3 x 101-112"), "76W x 76.3D, 101-112H")
		alone = lambda **item: arrange_rows([row("BED", 1, item_name="Bed (Oak)")], {"BED": item})[0]["small"]
		self.assertEqual(alone(lantav_colour="Oak", size="173.3 x 206 x 94.5"), ["Oak", "173.3W x 206D, 94.5H"])
		self.assertEqual((alone(size="43 x 69"), alone(size=None), alone(size="W 11 x D 85 (our estimate)")), (["43 x 69"], [], []))

	def test_one_picture_with_the_accessory(self):
		bed, drawer = {"id": "BED", "image": "1.png"}, {"id": "DRAWER", "image": "2.png", "words": {"shows_all": True}}
		recs, rows = {"BED": bed, "DRAWER": drawer}, [("BED", "Main"), ("DRAWER", "Accessory")]
		self.assertEqual(rules.set_picture(rows, recs), "2.png")
		self.assertEqual(rules.set_picture(rows[:1], recs), "")
		self.assertEqual(rules.set_picture([*rows, ("DRAWER", "Accessory")], recs), "")  # more accessories than it shows
		marks = {"lantav_set": "a", "lantav_set_picture": "2.png"}
		printed = arrange_rows([row("BED", 1, image="1.png", **marks), row("BOX", 1, image="2.png", lantav_role="Accessory", **marks)], {})
		self.assertEqual(printed[0]["pictures"], ["2.png"])

	def test_configuration(self):
		one, grey, top = (rules.arrange(n, RECS, alone=True) for n in (["B2", "D2"], ["B2", "D2G"], ["TOP"]))
		self.assertEqual(rules.configuration("Sample wardrobe", [(one, 2)], RECS), ("Sample wardrobe (2 x 2-door)", ["White doors, Oak body", "180W x 60D, 200H"], True))
		self.assertEqual(rules.configuration("Sample wardrobe", [(one, 1), (grey, 1)], RECS)[:2], ("Sample wardrobe (2 x 2-door)", ["180W x 60D, 200H"]))  # two colours: the rows show them
		self.assertEqual(rules.configuration("Sample wardrobe", [(one, 1), (top, 1)], RECS)[1], ["White doors, Oak body", "90W x 60D, 260H"])
		self.assertEqual(rules.section_name(one, RECS), ("2-door wardrobe, 90W x 60D, 200H", True))

	def test_what_joins_in_a_modular_range(self):
		piece = lambda product, words: rec(product, product, kind="Modular", product=product, brand_range="Row", words=words)
		wardrobe, dresser = piece("Row", {"modular_range": True}), piece("Row Dresser", {"modular_range": True, "whole": "Row"})
		self.assertEqual(rules.one_system([wardrobe, dresser]), "Row")
		self.assertEqual((rules.called(wardrobe), rules.called(dresser), rules.called(piece("Row Chest", {}))), ("Row", "Row", "Row Chest"))
		for other in (piece("Row Dresser", {}), {**dresser, "brand_range": "Other row"}, {**dresser, "kind": "Fixed"}):  # range not marked, another range, not modular
			with self.assertRaises(NotPossible):
				rules.one_system([wardrobe, other])

	def test_top_units(self):
		inside, alone = rules.arrange(["B2", "D2", "TOP"], RECS, alone=True), rules.arrange(["TOP"], RECS, alone=True)
		low = rules.arrange(["B2", "D2"], RECS, alone=True)
		self.assertEqual(rules.section_name(inside, RECS), ("2-door wardrobe with top unit, 90W x 60D, 260H", True))
		self.assertEqual(rules.configuration("Sample wardrobe", [(low, 1), (inside, 1)], RECS),
		                 ("Sample wardrobe (2-door + 2-door with top unit)", ["White doors, Oak body", "180W x 60D, 260H"], True))  # only one has it
		self.assertEqual(rules.configuration("Sample wardrobe", [(inside, 1)], RECS)[0], "Sample wardrobe (2-door) with top unit")
		self.assertEqual(rules.configuration("Sample wardrobe", [(inside, 1), (inside, 1)], RECS)[0], "Sample wardrobe (2 x 2-door) with top units")
		self.assertEqual(rules.configuration("Sample wardrobe", [(low, 3), (alone, 2)], RECS)[0], "Sample wardrobe (3 x 2-door) with 2 x top unit")
		wide = {**RECS, "TOP2": {**RECS["TOP"], "id": "TOP2", "words": {**RECS["TOP"]["words"], "w": 45, "short": "top unit 45W"}}}
		self.assertEqual(rules.configuration("Sample wardrobe", [(low, 3), (alone, 1), ([("TOP2", rules.MAIN)], 1)], wide)[0], "Sample wardrobe (3 x 2-door) with top units")  # the rows say which
		self.assertEqual(rules.configuration("Sample wardrobe", [(low, 2), (alone, 2)], RECS)[0], "Sample wardrobe (2 x 2-door) with top units")
		self.assertEqual(rules.configuration("Sample wardrobe", [(alone, 1)], RECS)[:2], ("Sample wardrobe (top unit)", ["90W x 60D, 60H"]))

	def test_ends_colours_and_short_names_of_rows(self):
		def piece(id_, own, **words):
			return {"id": id_, "name": f"Sample sofa {id_} ({own})", "product": "Sample", "variant": "", "colour": own, "words": words}

		recs = {r["id"]: r for r in (piece("R", "Fabric Red", short="3 seater RH", colour="Red fabric", end="right", w=170, d=77), piece("L", "Fabric Red", short="3 seater LH", colour="Red fabric", end="left"),
			piece("T", "Brown", section="Corner table", short="corner table"), piece("P", "Oak", section="Side panel", extra=True), piece("B", "White", section="Open unit", body="White"))}
		one = lambda n: ([(n, rules.MAIN)], 1)
		self.assertEqual([s[0][0][0] for s in rules.in_row_order([one("P"), one("R"), one("T"), one("L")], recs)], ["L", "T", "R", "P"])  # as in the name, panels last
		self.assertEqual([rules.section_name(one(n)[0], recs)[0] for n in "RT"], ["3 seater RH, 170W x 77D", "Corner table"])
		self.assertEqual([rules.own_colour(one(n)[0], recs, "Red fabric") for n in "RTP"], ["", "Brown", "Oak"])
		self.assertEqual([rules.own_colour(one(n)[0], recs, "Oak doors, White body") for n in "BP"], ["", "Oak"])
		self.assertEqual(rules.own_colour([("B", rules.MAIN), ("P", "Part")], recs, ""), "")  # its parts say it

	def test_a_run_of_pieces(self):
		def piece(id_, short="", **words):
			return {"id": id_, "name": id_, "product": "Sample", "variant": "", "words": {"short": short, "range": "Sample sofa", **words}}

		recs = {r["id"]: r for r in (
			piece("RIGHT", "3 seater RH", end="right", colour="Red fabric", w=170, d=77, h=70), piece("LEFT", "2 seater LH", end="left", colour="Red fabric", w=120, d=77, h=70),
			piece("TABLE", "corner table", corner=True, w=75, d=75, h=50), piece("SEAT", "3 seater", colour="Beige leather", w=160, d=85, h=88),
			piece("CUSHION", "chaise", colour="Beige leather + Blue fabric", w=55, d=158, h=88), piece("ARM-L", "left armrest", arm="left"),
			piece("ARM-R", "right armrest", arm="right"), piece("OWN", "armrest", arm="left", arm_name="Armrest 1"), piece("PANEL", extra=True), piece("WHOLE", "1 seater", alone=True, w=80, d=77, h=70))}

		def show(*names):
			rows = [(n, "Part" if k else "Main") for k, n in enumerate(names)]
			return rules.set_name(rows, recs)[0], rules.set_info(rows, recs)

		self.assertEqual(show("RIGHT", "TABLE", "LEFT"), ("Sample sofa (2 seater LH + corner table + 3 seater RH)", ["Red fabric", "120W + corner 75W + 170W x 77D, 70H"]))
		self.assertEqual(show("SEAT", "CUSHION"), ("Sample sofa (3 seater + chaise)", ["Beige leather + Blue fabric", "215W x 158D, 88H"]))
		self.assertEqual(show("SEAT", "ARM-L", "ARM-R"), ("Sample sofa (3 seater) with armrests", ["Beige leather"]))  # the armrests have no size
		self.assertEqual(show("SEAT", "ARM-R")[0], "Sample sofa (3 seater) with right armrest")
		self.assertEqual(show("SEAT", "OWN")[0], "Sample sofa (3 seater) with Armrest 1")
		self.assertEqual(show("WHOLE", "LEFT")[1], ["Red fabric"])  # they stand side by side, not joined
		self.assertEqual(show("SEAT", "LEFT")[0], "Sample sofa (2 seater LH + 3 seater)")  # two colours: each row shows its own
		self.assertEqual(rules.configuration("Sample", [([("SEAT", "Main")], 1), ([("PANEL", "Main")], 1)], recs), ("Sample sofa (3 seater)", ["Beige leather", "160W x 85D, 88H"], True))

	def test_one_seat_with_its_armrests_is_one_product(self):
		def part(id_, **words):
			return {"id": id_, "name": id_, "product": "Sample", "variant": "part: " + id_, "words": words}

		recs = {r["id"]: r for r in (
			part("FRAME", short="3 seater", section="3 seater", single="{seats} sofa ({back} with {armrest})", range="Sample sofa", colour="Red", w=197, d=78.5, h=79.5, whole_d=81.5),
			part("BACK", back="plain back", seats="3 seater", colour="Red"), part("WIDE", back="back 2", seats="2 seater XL", turns="2 seater XL", colour="Red"),
			part("LEFT", arm="left", arm_name="Armrest 1", armrest="armrest 1", aw=18.5, short="left", colour="Red"), part("RIGHT", arm="right", aw=18.5, armrest="armrest 1", colour="Red"))}

		def rows(*names):
			return [(n, "Part" if k else "Main") for k, n in enumerate(names)]

		arms = (rows("LEFT", "RIGHT"), 1)
		self.assertEqual(rules.configuration("S", [(rows("FRAME", "BACK"), 1), arms], recs), ("3 seater sofa (plain back with armrest 1)", ["Red", "234W x 81.5D, 79.5H"], True))
		self.assertEqual(rules.configuration("S", [(rows("FRAME", "WIDE"), 1), arms], recs)[0], "2 seater XL sofa (back 2 with armrest 1)")
		self.assertEqual(rules.configuration("S", [(rows("FRAME", "BACK"), 1)], recs)[0], "Sample sofa (3 seater)")  # no armrest chosen: the usual name
		self.assertEqual(rules.configuration("S", [(rows("FRAME", "WIDE"), 1), (rows("FRAME", "BACK"), 1), arms], recs)[0], "Sample sofa (2 seater XL + 3 seater) with Armrest 1")
		self.assertEqual(rules.section_name(rows("FRAME", "WIDE"), recs)[0], "2 seater XL, 197W x 78.5D, 79.5H")
		stool = {"STOOL": part("STOOL", single="Sample stool", short="stool", colour="Red leather"), "SEAT": part("SEAT", colour="Blue fabric")}
		self.assertEqual(rules.configuration("S", [(rows("STOOL", "SEAT"), 1)], stool), ("Sample stool", ["Red leather + Blue fabric"], True))

	def test_joined_seats(self):
		def part(id_, **words):
			return {"id": id_, "name": id_, "product": "Sample", "variant": "part: " + id_, "words": words}

		seat = {"noun": "Sample sofa", "colour": "Red", "d": 78.5, "h": 79.5, "whole_d": 81.5}
		recs = {r["id"]: r for r in (
			part("THREE", short="3 seater", w=197, **seat), part("TWO", short="2 seater", w=132, **seat),
			part("B3", back="back 3", seats="3 seater", count=3), part("B2", back="back 3", seats="2 seater", count=2), part("B4", back="back 4", seats="2 seater", count=2),
			part("XL", back="back 3", seats="2 seater XL", turns="2 seater XL", count=2, large=True),
			part("LONG", short="long seat", add="long seat", sided=True, colour="Red", w=99.5, d=150.5, h=79.5, whole_d=153.5),
			part("STOOL", short="stool", add="stool", front=True, colour="Red", w=67, d=62.5), part("CORNER", short="corner", corner=True, colour="Red", w=81, d=81,
			l_name="{count} seater {large}L-shaped Sample sofa with corner"), part("PLAIN", back="plain back"),
			part("LEFT", arm="left", arm_name="Armrest 5", armrest="armrest 5", aw=27.5, part="Armrest 5, left"), part("RIGHT", arm="right", aw=27.5, armrest="armrest 5", part="Armrest 5, right"),
			part("JOIN", extra=True, section="Connector"))}

		def sec(*names):
			return [(n, "Part" if k else "Main") for k, n in enumerate(names)], 1

		three, two, xl, long, stool, corner, arms, join = (sec("THREE", "B3"), sec("TWO", "B2"), sec("THREE", "XL"), sec("LONG", "B3"), sec("STOOL"), sec("CORNER", "PLAIN"),
			sec("LEFT", "RIGHT"), sec("JOIN"))
		show = lambda *s, side="": rules.configuration("S", rules.in_row_order(list(s), recs, side), recs, side)[:2]
		self.assertEqual(show(join, arms, xl, long, side="right"), ("2 seater XL Sample sofa + long seat (back 3 with armrest 5)",
			["Red", "351.5W x 153.5D, 79.5H", "Long seat on the right"]))
		self.assertEqual(show(three, stool, arms), ("3 seater Sample sofa + stool (back 3 with armrest 5)", ["Red", "252W x 144D, 79.5H"]))  # in front: it adds depth
		self.assertEqual(show(three, corner, two, arms, side="left"), ("5 seater L-shaped Sample sofa with corner (back 3 with armrest 5)",
			["Red", "305.5W x 240.5D, 79.5H", "3 seater on the left"]))
		self.assertEqual(show(two, corner, three, arms, side="right")[1][1:], ["305.5W x 240.5D, 79.5H", "3 seater on the right"])  # the long side leads
		self.assertEqual(show(three, corner, xl, arms)[0], "5 seater large L-shaped Sample sofa with corner (back 3 with armrest 5)")
		self.assertEqual(show(three, long)[1][-1], "Long seat: left or right to be confirmed")
		self.assertEqual(show(three, corner, sec("TWO", "B4"), arms)[0], "5 seater L-shaped Sample sofa with corner (armrest 5)")  # two backs: the rows say which
		order = lambda *s, side="": [r[0][0][0] for r in rules.in_row_order(list(s), recs, side)]
		self.assertEqual(order(join, arms, long, three, side="right"), ["THREE", "LONG", "LEFT", "JOIN"])
		self.assertEqual(order(three, long, arms, side="left"), ["LONG", "THREE", "LEFT"])
		self.assertEqual(order(three, two, corner, arms, side="right"), ["TWO", "CORNER", "THREE", "LEFT"])
		self.assertEqual([rules.side_of(s, recs) for s in ([three, long], [three, corner, two], [three, stool], [three, corner, three], [arms])], ["long seat", "3 seater", "", "", ""])
		self.assertEqual([rules.part_name(recs["LEFT"], arms[0], recs, titled=t) for t in (True, False)], ["Left", "Armrest 5, left"])
	def test_the_list_of_sections(self):
		def part(id_, variant, goes_with="", colour="", **words):
			return {"id": id_, "name": id_, "product": "Sample", "variant": "part: " + variant, "colour": colour, "goes_with": goes_with, "words": words}

		recs = {r["id"]: r for r in (
			part("M", "unit main body, 90W", "D", "White", section="Door unit", w=90, part="Main body (White)"), part("A", "unit add-on body, 90W", "D", "White", section="Door unit", w=90, part="Add-on body (White)"),
			part("S", "seat frame", "D", section="3 seater", w=197), part("D", "doors"), part("J", "connector", section="Connector", extra=True))}
		self.assertEqual(rules.section_labels(recs), {"M": ("section", "Door unit, 90W · main body"), "A": ("section", "Door unit, 90W · add-on body"), "S": ("section", "3 seater, 197W"),
			"D": ("spare", "doors"), "J": ("single", "Connector")})
		backs = [part("P", "back plain", colour="Red", step="Backrest", part="Plain backrest (Red)"), part("X", "back XL", colour="Red + Blue", step="Backrest", part="Backrest 1 (Red + Blue)", turns="2 seater XL")]
		self.assertEqual((rules.label(backs), [rules.option_text(b, backs) for b in backs]), ("Backrest", ["Plain backrest (Red)", "Backrest 1 (Red + Blue), 2 seater XL"]))
		legs = [part("L1", "legs", colour="Black", step="Legs", part="Legs (Black)"), part("L2", "legs", colour="Chrome", step="Legs", part="Legs (Chrome)")]
		self.assertEqual((rules.label(legs), rules.option_text(legs[0], legs)), ("Legs", "Black"))

	def test_a_part_is_called_without_the_product_it_belongs_to(self):
		"""Names of 2 Jan 2027: the product first, a comma, then the part."""
		doors = [rec(i, i, "part: Slimline 2 Door wardrobe, " + part, product="Slimline 2 Door") for i, part in (("D1", "set of doors"), ("D2", "set of doors"))]
		self.assertEqual(rules.label(doors), "Set of doors")
		self.assertEqual(rules.part_word(rec("X", "X", "part: swivel mechanism")), "swivel mechanism")
		self.assertEqual(rules.part_word(rec("S", "S", "L-shape sofa, LH")), "L-shape sofa, LH")  # a product of its own keeps its whole name

	def test_a_product_of_one_section_has_no_row_for_it(self):
		one = {"lantav_set": "a", "lantav_set_name": "Sofa", "lantav_set_qty": 1, "lantav_section_name": "", "lantav_section_qty": 1}
		out = arrange_rows([row("FRAME", 100, lantav_section="a-1", **one), row("BACK", 10, lantav_section="a-1", **one), row("LEFT", 5, lantav_section="a-2", **one)], {})
		self.assertEqual(([x["level"] for x in out[0]["lines"]], out[0]["whole"]["amount"]), (["part"] * 3, 115))

	def test_words_of_a_part_that_is_not_an_accessory(self):
		recs = {**RECS, "B2": {**RECS["B2"], "quote_name": "Sample wardrobe", "words": {"look": "{doors}"}}, "MIRROR": rec("MIRROR", "Mirror (wave)", words={"with": "wave mirror"}),
		        "D2": {**RECS["D2"], "words": {"doors": "White", "size": "90 x 60 x 200"}}}
		rows = [("B2", "Main"), ("D2", "Part"), ("MIRROR", "Part")]
		self.assertEqual((rules.set_name(rows, recs), rules.set_info(rows, recs)), (("Sample wardrobe with wave mirror", True), ["White", "90W x 60D, 200H"]))
	def test_headings(self):
		self.assertEqual(rules.label([RECS["D2"], RECS["D2G"]]), "2-door doors")
		self.assertEqual(rules.label([RECS["L1"], RECS["L2"]]), "Gas lift")
		self.assertEqual(rules.option_text(RECS["D2"], [RECS["D2"], RECS["D2G"]]), "White")

	def test_the_same_width_is_no_heading(self):
		part = lambda variant: {"variant": f"part: {variant}", "words": {}}
		self.assertEqual(rules.label([part("Hanging rod, 45 cm wide"), part("Shelf, 45 cm wide")]), "Choose one")

	def test_doors_in_two_heights_say_their_height(self):
		door = lambda i, variant: {"id": i, "name": variant, "variant": f"part: {variant}", "colour": "Oak", "words": {"part": "Door set (Oak)"}}
		long, low, top = door("L", "Row unit, set of doors, 45 cm wide, 258 cm high, RH"), door("S", "Row unit, set of doors, 45 cm wide, 198 cm high"), door("T", "Row top unit, set of doors, 45 cm wide, 60 cm high")
		self.assertEqual([rules.option_text(long, [long, low]), rules.option_text(low, [long, low], [top])], ["Oak, 258 cm high, RH", "Oak, 198 cm high + 60 cm high"])
		both = {"S": low, "T": top}
		self.assertEqual([rules.part_name(r, [("S", ""), ("T", "")], both) for r in (low, top)], ["Door set, 198 cm high (Oak)", "Door set, 60 cm high (Oak)"])
		both["T"] = {**top, "colour": "Red", "words": {"part": "Door set (Red)"}}
		self.assertEqual([rules.part_name(r, [("S", ""), ("T", "")], both) for r in both.values()], ["Door set, 198 cm high (Oak)", "Door set, 60 cm high (Red)"])
		self.assertEqual(rules.part_name(long, [("L", "")], {"L": long}), "Door set (Oak)")


def row(code, rate, qty=1, **more):
	return {"item_code": code, "item_name": code, "rate": rate, "qty": qty, "amount": rate * qty, "cgst_rate": 9, "sgst_rate": 9,
	        "cgst_amount": rate * qty * 0.09, "sgst_amount": rate * qty * 0.09, **more}


class TestPrintedRows(unittest.TestCase):
	def test_numbers_and_totals(self):
		bed = {"lantav_set": "a", "lantav_set_name": "Bed with storage", "lantav_set_info": "200W", "lantav_set_qty": 2}
		wardrobe = {"lantav_set": "b", "lantav_set_name": "Wardrobe", "lantav_set_qty": 1}
		first = {**wardrobe, "lantav_section": "b-1", "lantav_section_name": "2-door", "lantav_section_qty": 2}
		rows = [row("SOFA", 100), row("BED", 1000, 2, **bed), row("LIFT", 50, 2, **bed), row("BODY", 500, 2, **first), row("DOORS", 0, 2, **first),
		        row("SHELF", 10, **{**wardrobe, "lantav_section": "b-2", "lantav_section_name": "Shelf", "lantav_section_qty": 1})]
		rows[0]["item_name"] = "Sofa (Red)"
		out = arrange_rows(rows, {"SOFA": {"lantav_id": "SOFA", "lantav_colour": "Red"}})
		self.assertEqual((out[0]["name"], out[0]["small"], out[1]["small"]), ("Sofa", ["Red"], ["200W"]))
		seat = lambda said: arrange_rows([row("SEAT", 100, **{"lantav_set": "s", "lantav_set_name": "Sofa (1 seater)", "lantav_set_info": said, "lantav_set_qty": 1})],
			{"SEAT": {"lantav_colour": "Fabric Red", "size": "81 x 77 x 73.5"}})[0]["small"]
		self.assertEqual((seat("Red fabric\n81W x 77D, 73.5H"), seat("Red fabric"), seat("")), (["Red fabric", "81W x 77D, 73.5H"],) * 2 + (["81W x 77D, 73.5H"],))
		self.assertEqual([p["no"] for p in out], [1, 2, 3])
		self.assertEqual((out[0]["single"]["code"], out[0]["single"]["items"]), ("", ["SOFA"]))  # our own number is not told to the customer
		self.assertEqual((out[1]["whole"]["rate"], out[1]["whole"]["qty"], out[1]["whole"]["amount"]), (1050, 2, 2100))
		self.assertEqual([x["level"] for x in out[2]["lines"]], ["section", "code", "code", "section"])
		self.assertEqual((out[2]["lines"][0]["rate"], out[2]["lines"][0]["unpriced"]), (500, 1))
		self.assertEqual(out[2]["lines"][3]["code"], "SHELF")  # a section of one code carries it itself
		self.assertAlmostEqual(sum(p["whole"]["total"] for p in out), sum(r["amount"] for r in rows) * 1.18)

	def test_a_star_where_the_picture_is_only_for_reference(self):
		one = lambda note="", **more: arrange_rows([row("BED", 1, image="1.png", **more)], {"BED": {"note": note}})[0]["reference"]
		self.assertEqual((one(), one("picture shows another colour"), one("size to be confirmed")), (False, True, False))
		self.assertTrue(one('colour to be confirmed (price list: "Tr Pe")'))
		self.assertTrue(one(lantav_set="a", lantav_set_reference=1))
		self.assertFalse(one("picture shows it with the drawer", lantav_set="a"))  # put together: decided when it was added, the photo may show just this
		joined = [("B2", "Main"), ("D2", "Part")]
		self.assertEqual(rules.set_look(joined, RECS), "")
		self.assertFalse(arrange_rows([row("BED", 1)], {"BED": {"note": "picture shows another colour"}})[0]["reference"])  # no picture, no star
		self.assertEqual([rules.only_reference(r) for r in ({"words": {"look": "{top} top"}}, {"note": ""}, {})], [True, False, False])

	def test_one_colour_is_said_once(self):
		name = lambda shelf, legs: rules.set_name([("TOP", "Main"), ("BAR", rules.CHOSEN)], {
			"TOP": rec("TOP", "Sample top", "part: top", quote_name=f"Sample table with {shelf} shelf and {{legs}} metal legs"), "BAR": rec("BAR", "Sample bar", "part: bar", words={"legs": legs})})[0]
		self.assertEqual((name("black", "black"), name("black", "brown")), ("Sample table with black shelf and metal legs", "Sample table with black shelf and brown metal legs"))

	def test_an_unsure_code_is_said_beside_its_price(self):
		said = lambda rate=100, **item: arrange_rows([{**row("BED", 1), "rate": rate}], {"BED": item})[0]["single"]["provisional"]
		self.assertEqual([said(lantav_supply_status=s) for s in ("Orderable", "Doubt", "Ask Interio")], [False, True, True])
		self.assertTrue(said(lantav_supply_status="Orderable", lantav_price_status="Provisional"))
		self.assertFalse(said(rate=0, lantav_supply_status="Doubt"))  # without a price the figures say it already

	def test_a_remark_stands_at_the_star(self):
		shown = lambda image: arrange_rows([row("BED", 1, image=image, lantav_set="a", lantav_set_info="Oak\n* Tables not included"), row("L1", 1, lantav_set="a")], {})[0]
		self.assertEqual([shown("1.png")[k] for k in ("small", "reference")], [["Oak", "* Tables not included"], True])
		self.assertEqual([shown("")[k] for k in ("small", "reference")], [["Oak", "Tables not included"], False])  # no picture, no star

	def test_a_price_that_is_not_final_stays_with_us(self):
		rows = [row("BED", 100), {**row("OLD", 40, 2), "discount_amount": 5}]
		info = {"OLD": {"lantav_id": "x", "note": "not quoted until the brand confirms: Are the arms included?"}}
		theirs, ours = arrange_rows(rows, info), arrange_rows(rows, info, ours=True)
		self.assertEqual([(p["whole"]["priced"], p["whole"]["total"]) for p in theirs], [(True, 118), (False, 0)])
		self.assertEqual((theirs[1]["whole"]["before"], theirs[1]["whole"]["charged"], theirs[1]["whole"]["qty"]), (0, 0, 2))
		self.assertEqual([p["whole"]["amount"] for p in ours], [100, 80])
		self.assertEqual(rows[1]["rate"], 40)  # the quotation itself is not touched

	def test_pictures(self):
		bed = {"lantav_set": "a", "lantav_set_name": "Bed", "lantav_set_qty": 1}
		rows = [row("BED", 1, image="1.png", **bed), row("LIFT", 1, image="2.png", lantav_role="Part", **bed), row("BOX", 1, image="3.png", lantav_role="Accessory", **bed)]
		self.assertEqual(arrange_rows(rows, {})[0]["pictures"], ["1.png", "3.png"])


class TestDiscountOnThePrint(unittest.TestCase):
	"""Made-up prices. A discount on a product shows on its line, one on the whole quotation only at the end."""

	def lines(self, **more):
		row = {"item_code": "A", "item_name": "Bed", "qty": 2, "rate": 1000, "amount": 2000, "net_amount": 2000, "cgst_rate": 9, "sgst_rate": 9,
		       "cgst_amount": 180, "sgst_amount": 180, **more}
		return arrange_rows([row], {})[0]["whole"]

	def test_none(self):
		w = self.lines()
		self.assertEqual((w["rate"], w["discount"], w["before"], w["gst"], w["before_gst"], w["charged"]), (1000, 0, 2000, 360, 360, 360))

	def test_on_the_product(self):
		w = self.lines(rate=900, discount_amount=100, amount=1800, net_amount=1800, cgst_amount=162, sgst_amount=162)
		self.assertEqual((w["rate"], w["discount"], w["amount"], w["before"], w["gst"], w["before_gst"]), (1000, 10, 1800, 2000, 324, 360))

	def test_on_the_whole_quotation(self):
		w = self.lines(net_amount=1900, cgst_amount=171, sgst_amount=171)
		self.assertEqual((w["rate"], w["discount"], w["amount"], w["gst"], w["charged"], w["before_gst"]), (1000, 0, 2000, 360, 342, 360))
