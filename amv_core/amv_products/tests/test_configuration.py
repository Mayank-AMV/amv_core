"""Product configuration - what goes together, without a database."""

from frappe.tests import UnitTestCase

from amv_core.amv_products.configuration import choices_of, linked_ids, split_links, what_goes_together


def product(name, variant="", state="Approved", **links):
	return {"name": name, "item": name if state == "Approved" else None, "lantav_approval": state, "lantav_variant": variant, "lantav_kind": "With parts", **links}


BED = product("BED", "king bed", lantav_needs="LIFT-1 / LIFT-2", lantav_size="1 x 2 x 3")
LIFT_1, LIFT_2 = product("LIFT-1", "part: gas lift", quote_words="{}"), product("LIFT-2", "part: gas lift", "Waiting", quote_words="{}")
DRAWER = product("DRAWER", "part: drawer", lantav_accessory_for="BED")


def lines(*rows):
	return {x["row"]["name"]: x for x in what_goes_together(rows)}


class TestConfiguration(UnitTestCase):
	def test_links(self):
		self.assertEqual(split_links("A / B + C"), [["A", "B"], ["C"]])
		self.assertEqual(split_links(None), [])

	def test_an_option_may_bring_another_part(self):
		text = "LONG / LOW & TOP + FRONT"
		self.assertEqual((split_links(text), linked_ids(text)), ([["LONG", "LOW"], ["FRONT"]], ["LONG", "LOW", "TOP", "FRONT"]))
		self.assertEqual(choices_of(text)[0][1], {"LOW": ["TOP"]})

	def test_bed_with_lift_and_drawer(self):
		out = lines(DRAWER, LIFT_1, LIFT_2, BED, product("CHAIR"))
		self.assertEqual(list(out), ["BED", "DRAWER", "LIFT-1", "LIFT-2"])  # by kind; the chair has nothing to say
		self.assertEqual([(x["kind"], x["reasons"]) for x in out.values()], [("Products with parts", []), ("Accessories", []), ("Parts", []), ("Parts", ["Waits for approval"])])
		self.assertEqual(out["BED"]["choices"], [{"what": "Must have", "ids": ["LIFT-1", "LIFT-2"]}])
		self.assertEqual(out["LIFT-1"]["choices"], [{"what": "Chosen with", "ids": ["BED"]}])
		self.assertEqual(out["DRAWER"]["choices"], [{"what": "Belongs to", "ids": ["BED"]}])

	def test_gaps_are_named(self):
		self.assertEqual(lines(BED, LIFT_2)["BED"]["reasons"], ["No part to choose is approved"])
		self.assertEqual(lines(DRAWER)["DRAWER"]["reasons"], ["Its product is not approved"])
		self.assertEqual(lines(LIFT_1)["LIFT-1"]["reasons"], ["No product here uses it"])
		self.assertEqual(lines(LIFT_2)["LIFT-2"]["reasons"], ["Waits for approval"])
		self.assertEqual(lines(product("TABLE", lantav_note="not quoted until Godrej confirms"))["TABLE"]["reasons"], ["Quoted without a price"])
		self.assertEqual(lines(product("OLD", "part: x", "Switched off", lantav_optional="BED"), BED, LIFT_1)["OLD"]["status"], "Needs a look")

	def test_body_must_have_doors_but_a_seat_may_stand_alone(self):
		doors = product("DOORS", "part: doors", lantav_kind="Modular")
		body = product("BODY", "part: body", lantav_goes_with="DOORS", lantav_kind="Modular")
		seat = product("SEAT", "1 seater", lantav_goes_with="DOORS", lantav_kind="Modular")
		out = lines(body, seat, doors)
		self.assertEqual([out[n]["choices"][0]["what"] for n in ("BODY", "SEAT")], ["Must have", "Can have"])
		self.assertEqual(out["BODY"]["kind"], "Modular products")