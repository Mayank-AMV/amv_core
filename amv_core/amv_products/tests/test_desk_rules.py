"""AMV Products - the rules behind the Products page, without a database."""

from datetime import datetime, timedelta

from frappe.tests import UnitTestCase

from amv_core.amv_products.rules import (
	GST_NO_RATE,
	FeedError,
	browse,
	clean_hsn,
	clean_reason,
	current_price,
	decision,
	gst_check,
	line_state,
	price_story,
	rates_today,
	reasons_to_look,
	run_state,
)

GOOD = {"gst_hsn_code": "94016100", "item_code": "MAKER-1", "lantav_id": "ABC-V1", "lantav_supply_status": "Orderable", "lantav_hsn_status": "Provisional",
        "lantav_price_status": "Price list"}
NOW = datetime(2026, 12, 21, 12, 0)


class TestDeskRules(UnitTestCase):
	def test_clean_product(self):
		self.assertEqual(reasons_to_look(GOOD, 100, 118), [])
		for status in ("Confirmed", "Set by hand"):
			self.assertEqual(reasons_to_look({**GOOD, "lantav_hsn_status": status}, 100, 100), [])
		self.assertEqual(reasons_to_look({"item_code": "MAKER-1", "lantav_id": "ABC-V1"}, None, None), ["HSN missing", "No supply status", "Price to be confirmed"])

	def test_every_reason(self):
		for change, basic, mrp, reason in (
			({"lantav_supply_status": "Doubt"}, 100, 118, "Code not sure"),
			({"lantav_supply_status": "Ask Interio"}, 100, 118, "Code to be confirmed"),
			({"lantav_supply_status": None}, 100, 118, "No supply status"),
			({"gst_hsn_code": ""}, 100, 118, "HSN missing"),
			({"item_code": "ABC-V1"}, 100, 118, "Code to be confirmed"),
			({"lantav_hsn_status": "Estimated"}, 100, 118, "HSN estimated"),
			({"lantav_hsn_status": None}, 100, 118, "HSN estimated"),
			({"lantav_price_status": "On request"}, None, None, "Price to be confirmed"),
			({}, None, 118, "Price to be confirmed"),
			({"lantav_price_status": "Provisional"}, 100, 118, "Price provisional"),
			({}, 100, None, "No MRP"),
			({}, 100, 99, "MRP lower than price"),
		):
			self.assertEqual(reasons_to_look({**GOOD, **change}, basic, mrp), [reason], change)

	def test_the_group_of_a_line(self):
		self.assertEqual(decision([]), "clean")
		for reasons in (["Code to be confirmed", "Price to be confirmed"], ["Code not sure"], ["HSN estimated"], ["Price provisional"]):
			self.assertEqual(decision(reasons), "confirm", reasons)
		# not known yet is no mistake; a figure that cannot be right is, whatever else stands on the line
		for wrong in ("HSN missing", "No supply status", "No MRP", "MRP lower than price", GST_NO_RATE, "MRP does not fit GST 18 %"):
			self.assertEqual(decision(["Code to be confirmed", wrong]), "error", wrong)
			self.assertEqual(decision([wrong], "Price 100.00 -> 10.00"), "error", wrong)
		self.assertEqual((decision([], "HSN a -> b"), decision(["HSN estimated"], "HSN a -> b")), ("change", "change"))

	def test_price_of_today(self):
		rows = [{"rate": 110, "valid_from": "2027-01-01"}, {"rate": 100, "valid_from": "2026-11-04"}, {"rate": 90, "valid_from": "2026-01-01"}]
		self.assertEqual(current_price(rows, "2026-12-21"), 100)
		self.assertEqual(current_price(rows, "2027-01-01"), 110)
		self.assertEqual(current_price(rows[:1], "2026-12-21"), 110)
		self.assertIsNone(current_price([], "2026-12-21"))

	def test_price_in_time(self):
		rows = [{"rate": 110, "valid_from": "2027-01-01"}, {"rate": 100, "valid_from": "2026-11-04"}, {"rate": 90, "valid_from": "2026-01-01"}]
		self.assertEqual(price_story(rows, "2026-12-21"), {"rate": 100, "since": "2026-11-04", "before": 90, "next": 110, "next_from": "2027-01-01"})
		self.assertEqual(price_story(rows[:1], "2026-12-21")["rate"], None)
		self.assertEqual(set(price_story([], "2026-12-21").values()), {None})

	def test_gst_rate_of_today(self):
		rows = [{"rate": 12, "valid_from": "2017-07-01"}, {"rate": 18, "valid_from": "2025-09-22"}, {"rate": 40, "valid_from": "2027-04-01"}]
		self.assertEqual(rates_today(rows, "2026-12-22"), [18.0])
		self.assertEqual(rates_today(rows, "2020-01-01"), [12.0])
		self.assertEqual(rates_today([{"rate": 18, "valid_from": None}], "2026-12-22"), [18.0])
		self.assertEqual(rates_today([{"rate": 12, "valid_from": None}, {"rate": 5, "valid_from": None}], "2026-12-22"), [5.0, 12.0])
		self.assertEqual(rates_today([], "2026-12-22"), [])
		self.assertEqual(rates_today(rows[2:], "2026-12-22"), [])

	def test_gst_against_price_and_mrp(self):
		# 10,000 + 18 % = 11,800
		self.assertEqual(gst_check([18.0], 10000, 11800), {"rate": "18 %", "implied": 18.0, "fits": True, "reason": ""})
		self.assertTrue(gst_check([18.0], 2000, 2360.9)["fits"])  # within a rupee: the price list rounds
		self.assertFalse(gst_check([18.0], 2000, 2365)["fits"])
		wrong = gst_check([12.0], 10000, 11800)
		self.assertEqual((wrong["fits"], wrong["reason"]), (False, "MRP does not fit GST 12 %"))
		self.assertTrue(gst_check([5.0, 18.0], 100, 118)["fits"])
		self.assertEqual(gst_check([5.0, 12.0], 100, 118)["rate"], "5 / 12 %")
		self.assertEqual(gst_check([], 100, 118), {"rate": "", "implied": 18.0, "fits": None, "reason": GST_NO_RATE})
		self.assertEqual(gst_check([18.0], None, None), {"rate": "18 %", "implied": None, "fits": None, "reason": ""})
		self.assertEqual(gst_check([18.0], 100, 99)["reason"], "")  # "MRP lower than price" says it already

	def test_hsn_and_reason_typed_by_hand(self):
		self.assertEqual(clean_hsn(" 9401 61.00 "), "94016100")
		for bad in ("", "94016", "9401610", "94O16100", None):
			self.assertRaises(FeedError, clean_hsn, bad)
		self.assertEqual(clean_reason("  bill   12 "), "bill 12")
		for bad in ("", " a ", None, "x" * 501):
			self.assertRaises(FeedError, clean_reason, bad)

	def test_tree(self):
		def item(code, group, product, variant, **more):
			return {"brand": "B", "lantav_division": "Home", "lantav_category": "Seats", "item_group": group, "lantav_product": product,
			        "lantav_variant": variant, "lantav_colour": "Red", "item_code": code, "lantav_approval": "Waiting", **more}

		items = [item("3", "Benches", "Two", "large"), item("2", "Benches", "One", "small", item="2", lantav_approval="Approved"), item("1", "Benches", "One", "large"),
		         item("4", "Stools", "One", "stool", lantav_approval="Switched off")]
		self.assertEqual([line_state(i) for i in items], ["Waiting", "On", "Waiting", "Off"])
		self.assertEqual(line_state({**items[1], "disabled": 1}), "Off")
		top = browse(items, [])
		self.assertEqual((len(top), top[0]["name"], top[0]["lines"], top[0]["products"], top[0]["on"], top[0]["waiting"]), (1, "B", 4, 3, 1, 2))
		self.assertEqual([e["name"] for e in browse(items, ["B", "Home", "Seats"])], ["Benches", "Stools"])
		products = browse(items, ["B", "Home", "Seats", "Benches"])
		self.assertEqual([(p["name"], [r["item_code"] for r in p["rows"]]) for p in products], [("One", ["1", "2"]), ("Two", ["3"])])
		self.assertEqual(browse([{**items[0], "lantav_range": "Cinq"}], ["B", "Home", "Seats", "Benches"])[0]["range"], "Cinq")
		self.assertEqual(browse(items, ["B", "Other"]), [])
		self.assertRaises(FeedError, browse, items, ["a", "b", "c", "d", "e"])

	def test_state_of_a_run(self):
		run = {"expected": 3, "made": 1, "changed": 1, "unchanged": 0, "refused": 0, "finished_on": None, "last_line_on": NOW}
		self.assertEqual(run_state(run, NOW + timedelta(minutes=5)), "Running")
		self.assertEqual(run_state(run, NOW + timedelta(minutes=16)), "Stopped after 2 of 3 lines")
		self.assertEqual(run_state({**run, "finished_on": NOW}, NOW), "Finished, but 2 of 3 lines came")
		self.assertEqual(run_state({**run, "refused": 1, "finished_on": NOW}, NOW), "Finished")
