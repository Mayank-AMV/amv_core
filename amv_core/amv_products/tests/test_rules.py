"""AMV Products - the feed rules, without a database."""

import base64
import hashlib

from frappe.tests import UnitTestCase

from amv_core.amv_products.rules import (
	PICTURE_MAX,
	FeedError,
	clean_facts,
	clean_picture,
	clean_pieces,
	clean_product,
	plan_facts,
	plan_pieces,
	plan_price,
	plan_product,
	reasons_to_look,
	waiting_change,
)

PIM = {
	"lantav_id": "ABC-bn-V1-RED", "item_code": "MAKER-CODE-1", "item_name": "Bench - Test - small bench - Red",
	"item_group": "Benches", "brand": "Test brand", "lantav_kind": "Fixed", "lantav_division": "Home", "lantav_category": "Seats",
	"lantav_product": "Test", "lantav_variant": "small bench", "lantav_colour": "Red",
}
FACTS = {
	"lantav_id": "ABC-bn-V1-RED", "stock_uom": "Nos", "gst_hsn_code": "94016100", "lantav_hsn_status": "Provisional",
	"lantav_supply_status": "Orderable", "lantav_price_status": "Price list", "lantav_source_note": "page 4",
	"prices": [{"kind": "basic", "rate": 100, "valid_from": "2026-11-04"}, {"kind": "mrp", "rate": 118.0, "valid_from": "2026-11-04"}],
}


def known(**changes):
	"""A product as it stands in AMV Products."""
	return {**clean_product(PIM), **clean_facts(FACTS)[0], "basic_rate": 100, "basic_from": "2026-11-04", **changes}


PNG = b"\x89PNG\r\n\x1a\n" + b"test picture"


def picture(name="ABC-bn-cp-x-RED-01.png", content=PNG):
	return {"name": name, "data": base64.b64encode(content).decode()}


class TestPicture(UnitTestCase):
	"""owner 22 Dec 2026 "Add pictures first": the line's main picture comes with it, as text"""

	def test_a_line_without_a_picture(self):
		self.assertIsNone(clean_picture(PIM))
		self.assertEqual(clean_product(PIM), PIM)

	def test_a_good_picture(self):
		got = clean_picture({**PIM, "image": picture()})
		self.assertEqual((got["name"], got["content"]), ("ABC-bn-cp-x-RED-01.png", PNG))
		self.assertEqual(got["check"], hashlib.md5(PNG).hexdigest())
		self.assertEqual(clean_product({**PIM, "image": picture()}), PIM)  # the picture never stands among the fields

	def test_wrong_pictures_are_refused(self):
		for bad in ("x", {"name": "a.png"}, {"name": "a.png", "data": "not base 64 !"}, picture(name="a.exe"),
		            picture(name="../a.png"), picture(content=b"GIF89a not a png"), picture(name="a.jpg"),
		            picture(content=b""), {**picture(), "more": 1}):
			self.assertRaises(FeedError, clean_picture, {**PIM, "image": bad})
		self.assertRaises(FeedError, clean_picture, {**PIM, "image": picture(content=PNG + b"x" * PICTURE_MAX)})


class TestClean(UnitTestCase):
	def test_good_halves(self):
		self.assertEqual(clean_product(PIM), PIM)
		self.assertEqual(clean_product({**PIM, "lantav_colour": None})["lantav_colour"], "")
		fields, prices = clean_facts(FACTS)
		self.assertEqual({p["price_list"]: p["rate"] for p in prices}, {"Standard Selling": 100.0, "MRP": 118.0})
		self.assertNotIn("prices", fields)

	def test_nothing_unknown_slips_in(self):
		for extra in ({"disabled": 0}, {"gst_hsn_code": "94016100"}, {"prices": []}, {"lantav_approval": "Approved"}, {"name": "x"}):
			self.assertRaises(FeedError, clean_product, {**PIM, **extra})
		for extra in ({"disabled": 0}, {"item_name": "x"}, {"valuation_rate": 1}, {"lantav_approval": "Approved"}):
			self.assertRaises(FeedError, clean_facts, {**FACTS, **extra})
		for wrong in (None, "x", [], 1):
			self.assertRaises(FeedError, clean_product, wrong)
			self.assertRaises(FeedError, clean_facts, wrong)

	def test_wrong_values(self):
		for change in ({"item_name": "x" * 141}, {"lantav_id": " "}, {"brand": ""}, {"lantav_kind": "Loose"}, {"item_code": 5}):
			with self.subTest(change=change):
				self.assertRaises(FeedError, clean_product, {**PIM, **change})
		for change in (
			{"gst_hsn_code": "some words"}, {"gst_hsn_code": ""}, {"gst_hsn_code": "9401"}, {"gst_hsn_code": 94016100},
			{"lantav_hsn_status": "Confirmed"}, {"lantav_hsn_status": "Set by hand"}, {"lantav_hsn_status": ""},
			{"lantav_supply_status": "ORDERABLE"}, {"prices": []}, {"lantav_price_status": "On request"}, {"stock_uom": ""},
			{"prices": [{"kind": "cost", "rate": 1, "valid_from": "2026-11-04"}]},
			{"prices": [{"kind": "basic", "rate": 0, "valid_from": "2026-11-04"}]},
			{"prices": [{"kind": "basic", "rate": float("nan"), "valid_from": "2026-11-04"}]},
			{"prices": [{"kind": "basic", "rate": 1, "valid_from": "4 Nov 2026"}]},
			{"prices": [FACTS["prices"][0], FACTS["prices"][0]]},
		):
			with self.subTest(change=change):
				self.assertRaises(FeedError, clean_facts, {**FACTS, **change})

	def test_no_hsn_and_no_price(self):
		fields, prices = clean_facts({**FACTS, "gst_hsn_code": "", "lantav_hsn_status": "", "prices": [], "lantav_price_status": "On request"})
		self.assertEqual((fields["gst_hsn_code"], prices), ("", []))


COMBO = {**PIM, "lantav_id": "ABC-bn-V1-RED-PX1", "item_code": "ABC-bn-V1-RED-PX1", "item_name": "Test Small bench (Red) with cushion",
         "lantav_kind": "Combination", "lantav_variant": "small bench with cushion",
         "pieces": [{"lantav_id": "ABC-bn-V1-RED", "item_code": "MAKER-CODE-1", "qty": 1},
                    {"lantav_id": "ABC-bn-V2-FNC", "item_code": "MAKER-CODE-2", "qty": 2}]}


class TestCombination(UnitTestCase):
	"""owner 22 Dec 2026 "Build combinations" (Rule Book 15.6 C8 a): a line + an optional accessory, sold as one"""

	def test_a_good_combination(self):
		fields = clean_product(COMBO)
		self.assertNotIn("pieces", fields)  # the pieces never stand among the fields
		self.assertEqual(clean_pieces(COMBO, fields["lantav_kind"]),
		                 [{"piece_id": "ABC-bn-V1-RED", "item_code": "MAKER-CODE-1", "qty": 1},
		                  {"piece_id": "ABC-bn-V2-FNC", "item_code": "MAKER-CODE-2", "qty": 2}])
		self.assertEqual(clean_pieces(PIM, "Fixed"), [])

	def test_wrong_pieces_are_refused(self):
		one, two = COMBO["pieces"]
		for bad in (None, [], [one], "x", [one, one], [one, {**two, "qty": 0}], [one, {**two, "qty": 1.5}], [one, {**two, "qty": True}],
		            [one, {**two, "lantav_id": COMBO["lantav_id"]}], [one, {**two, "more": 1}], [one, {"lantav_id": "X", "qty": 1}],
		            [one, {**two, "item_code": ""}], [one] * 11):
			with self.subTest(bad=bad):
				self.assertRaises(FeedError, clean_pieces, {**COMBO, "pieces": bad}, "Combination")
		self.assertRaises(FeedError, clean_pieces, {**PIM, "pieces": COMBO["pieces"]}, "Fixed")  # only a combination has pieces

	def test_pieces_change_only_before_erpnext(self):
		now = clean_pieces(COMBO, "Combination")
		self.assertEqual(plan_pieces({"pieces": now}, now), (None, []))
		new = [now[0], {**now[1], "qty": 1}]
		self.assertEqual(plan_pieces({"pieces": now}, new), (new, []))
		kept, flags = plan_pieces({"pieces": now, "item": "ABC-bn-V1-RED-PX1"}, new)
		self.assertEqual((kept, len(flags)), (None, 1))

	def test_reasons(self):
		row = {**clean_product(COMBO), "lantav_supply_status": "Orderable", "gst_hsn_code": "94016100", "lantav_hsn_status": "Provisional",
		       "lantav_price_status": "Price list"}
		self.assertEqual(reasons_to_look(row, 100, 118), [])  # its own ID as its code is no reason: the pieces carry the brand's codes
		self.assertEqual(reasons_to_look({**row, "pieces_waiting": ["ABC-bn-V2-FNC"]}, 100, 118), ["Approve its pieces first: ABC-bn-V2-FNC"])


class TestPlanProduct(UnitTestCase):
	def test_same_again_changes_nothing(self):
		def asked():
			self.fail("the documents need not be searched when nothing differs")

		self.assertEqual(plan_product(known(), PIM, asked), ({}, []))
		self.assertEqual(plan_product(known(), {**PIM, "lantav_colour": "Blue"}, asked), ({"lantav_colour": "Blue"}, []))

	def test_identity_only_while_unused(self):
		new = {**PIM, "item_name": "New name", "item_code": "NEW", "lantav_colour": "Blue"}
		self.assertEqual(plan_product(known(), new, lambda: False)[0], {"item_name": "New name", "item_code": "NEW", "lantav_colour": "Blue"})
		changes, flags = plan_product(known(), new, lambda: True)
		self.assertEqual((changes, len(flags)), ({"lantav_colour": "Blue"}, 2))


class TestPlanFacts(UnitTestCase):
	def plan(self, current, **new):
		return plan_facts(current, clean_facts({**FACTS, **new})[0])

	def test_first_time_and_same_again(self):
		changes, flags = self.plan({**PIM, "stock_uom": "Nos"})
		self.assertEqual(changes["gst_hsn_code"], "94016100")
		self.assertEqual((flags, self.plan(known())), ([], ({}, [])))

	def test_decided_hsn_is_kept(self):
		for status in ("Confirmed", "Set by hand"):
			now = known(lantav_hsn_status=status, gst_hsn_code="94017100", lantav_source_note="bill")
			changes, flags = self.plan(now)
			self.assertEqual((changes, len(flags)), ({}, 1))
			self.assertEqual(self.plan(known(lantav_hsn_status=status)), ({}, []))

	def test_estimated_hsn_is_replaced_but_never_wiped(self):
		now = known(lantav_hsn_status="Estimated", gst_hsn_code="94017100")
		self.assertEqual(self.plan(now)[0], {"gst_hsn_code": "94016100", "lantav_hsn_status": "Provisional"})
		self.assertEqual(self.plan(now, gst_hsn_code="", lantav_hsn_status=""), ({}, []))

	def test_unit_only_before_the_item(self):
		self.assertEqual(self.plan(known(), stock_uom="Set")[0], {"stock_uom": "Set"})
		changes, flags = self.plan(known(item="X"), stock_uom="Set")
		self.assertEqual((changes, len(flags)), ({}, 1))

	def test_a_price_is_not_made_on_request(self):
		none = {"prices": [], "lantav_price_status": "On request"}
		self.assertEqual(self.plan(known(), **none)[0], {})
		self.assertEqual(self.plan(known(basic_rate=0), **none)[0], {"lantav_price_status": "On request"})


class TestWaitingChange(UnitTestCase):
	ROWS = {"basic": [{"rate": 100, "valid_from": "2026-11-04"}]}

	def test_words(self):
		self.assertEqual(waiting_change(known(), "94016100", self.ROWS), "")
		self.assertEqual(waiting_change(known(gst_hsn_code="94017100"), "94016100", self.ROWS), "HSN 94016100 -> 94017100")
		new = known(basic_rate=110, basic_from="2026-12-01", mrp_rate=130, mrp_from="2026-12-01")
		self.assertEqual(waiting_change(new, "94016100", self.ROWS), "Price 100.00 -> 110.00 from 2026-12-01; MRP none -> 130.00 from 2026-12-01")

	def test_older_proposal_does_not_wait(self):
		self.assertEqual(waiting_change(known(basic_rate=90, basic_from="2026-01-01"), "94016100", self.ROWS), "")


class TestPlanPrice(UnitTestCase):
	NEW = {"price_list": "MRP", "rate": 100.0, "valid_from": "2026-11-04"}

	def test_prices(self):
		self.assertEqual(plan_price([], self.NEW), "add")
		self.assertEqual(plan_price([{"rate": 100, "valid_from": "2026-11-04"}], self.NEW), "same")
		self.assertEqual(plan_price([{"rate": 100, "valid_from": "2026-01-01"}], self.NEW), "same")
		self.assertEqual(plan_price([{"rate": 90, "valid_from": "2026-01-01"}], self.NEW), "add")
		self.assertEqual(plan_price([{"rate": 100, "valid_from": "2026-01-01"}, {"rate": 90, "valid_from": "2026-02-01"}], self.NEW), "add")
		self.assertIn("same date", plan_price([{"rate": 90, "valid_from": "2026-11-04"}], self.NEW))
		self.assertIn("older", plan_price([{"rate": 90, "valid_from": "2027-01-01"}], self.NEW))
