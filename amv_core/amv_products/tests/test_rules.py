"""AMV Products - the feed rules, without a database."""

from frappe.tests import UnitTestCase

from amv_core.amv_products.rules import FeedError, clean, plan_changes, plan_price

LINE = {
	"lantav_id": "ABC-bn-V1-RED", "item_code": "MAKER-CODE-1", "item_name": "Bench - Test - small bench - Red",
	"item_group": "Benches", "brand": "Test brand", "stock_uom": "Nos", "gst_hsn_code": "94016100",
	"lantav_hsn_status": "Provisional", "lantav_supply_status": "Orderable", "lantav_price_status": "Price list",
	"lantav_kind": "Fixed", "lantav_division": "Home", "lantav_category": "Seats", "lantav_product": "Test",
	"lantav_variant": "small bench", "lantav_colour": "Red",
	"prices": [{"kind": "basic", "rate": 100, "valid_from": "2026-11-04"}, {"kind": "mrp", "rate": 118.0, "valid_from": "2026-11-04"}],
}


def line(**changes):
	return {**LINE, **changes}


def item(**changes):
	return {**clean(LINE)[0], **changes}


def yes():
	return True


def no():
	return False


class TestClean(UnitTestCase):
	def test_good_line(self):
		fields, prices = clean(LINE)
		self.assertEqual(fields["lantav_source_note"], "")
		self.assertEqual({p["price_list"]: p["rate"] for p in prices}, {"Standard Selling": 100.0, "MRP": 118.0})
		self.assertNotIn("disabled", fields)

	def test_nothing_unknown_slips_in(self):
		for extra in ({"disabled": 0}, {"valuation_rate": 1}, {"docstatus": 1}, {"name": "x"}):
			self.assertRaises(FeedError, clean, line(**extra))

	def test_wrong_values(self):
		bad = [
			{"gst_hsn_code": "some words"}, {"gst_hsn_code": ""}, {"gst_hsn_code": "9401"}, {"gst_hsn_code": 94016100},
			{"lantav_hsn_status": "Confirmed"}, {"lantav_supply_status": "ORDERABLE"}, {"item_name": "x" * 141},
			{"lantav_id": " "}, {"prices": []}, {"lantav_price_status": "On request"},
			{"prices": [{"kind": "cost", "rate": 1, "valid_from": "2026-11-04"}]},
			{"prices": [{"kind": "basic", "rate": 0, "valid_from": "2026-11-04"}]},
			{"prices": [{"kind": "basic", "rate": float("nan"), "valid_from": "2026-11-04"}]},
			{"prices": [{"kind": "basic", "rate": 1, "valid_from": "4 Nov 2026"}]},
			{"prices": [LINE["prices"][0], LINE["prices"][0]]},
		]
		for change in bad:
			with self.subTest(change=change):
				self.assertRaises(FeedError, clean, line(**change))

	def test_no_price(self):
		self.assertEqual(clean(line(prices=[], lantav_price_status="On request"))[1], [])


class TestPlanChanges(UnitTestCase):
	def test_same_again_changes_nothing(self):
		def asked():
			self.fail("the documents need not be searched when nothing differs")

		self.assertEqual(plan_changes(item(), item(), asked), ({}, []))
		self.assertEqual(plan_changes(item(lantav_source_note=None), item(), asked), ({}, []))

	def test_identity_only_while_unused(self):
		new = item(item_name="New name", item_code="NEW")
		self.assertEqual(plan_changes(item(), new, no), ({"item_name": "New name", "item_code": "NEW"}, []))
		changes, flags = plan_changes(item(), new, yes)
		self.assertEqual(changes, {})
		self.assertEqual(len(flags), 2)

	def test_supply_status_always(self):
		self.assertEqual(plan_changes(item(), item(lantav_supply_status="Doubt"), yes), ({"lantav_supply_status": "Doubt"}, []))

	def test_confirmed_hsn_is_kept(self):
		now = item(lantav_hsn_status="Confirmed", gst_hsn_code="94017100", lantav_source_note="bill of the brand")
		changes, flags = plan_changes(now, item(), no)
		self.assertEqual(changes, {})
		self.assertEqual(len(flags), 1)
		self.assertEqual(plan_changes(item(lantav_hsn_status="Confirmed"), item(), no), ({}, []))

	def test_estimated_hsn_is_replaced(self):
		now = item(lantav_hsn_status="Estimated", gst_hsn_code="94017100")
		self.assertEqual(plan_changes(now, item(), yes)[0], {"gst_hsn_code": "94016100", "lantav_hsn_status": "Provisional"})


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
