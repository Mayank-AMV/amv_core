"""AMV Products - what is still to be confirmed, and what an order cannot have yet, without a database."""

from frappe.tests import UnitTestCase

from amv_core.amv_products.missing import lines_that_stop, sheet, what_is_missing

FULL = {"item_name": "Bench", "item_code": "MAKER-1", "lantav_id": "ABC-V1", "item": "MAKER-1", "lantav_supply_status": "Orderable", "lantav_price_status": "Price list",
        "gst_hsn_code": "94016100", "lantav_hsn_status": "Provisional", "image": "/files/a.png", "lantav_size": "10 x 20 x 30"}


class TestMissing(UnitTestCase):
	def test_each_thing(self):
		self.assertEqual(what_is_missing(FULL), [])
		for change, words in (
			({"item_code": "ABC-V1"}, ["Code"]),
			({"lantav_supply_status": "Ask Interio", "lantav_price_status": "On request"}, ["Code", "Price"]),
			({"lantav_supply_status": "Doubt", "lantav_note": "code not sure"}, ["Code to check"]),
			({"lantav_hsn_status": "Estimated"}, ["HSN"]),
			({"item": None, "basic_rate": 0}, ["Price"]),
			({"item": None, "basic_rate": 100}, []),
			({"image": ""}, ["Picture"]),
			({"image": "", "lantav_variant": "part: door"}, []),
			({"lantav_note": "size to be confirmed; code to be confirmed with the brand before ordering"}, ["Code", "Size"]),
			({"lantav_note": "colour to be confirmed (price list: Red)"}, ["Colour"]),
			({"lantav_note": "picture shows another colour"}, []),
		):
			self.assertEqual(what_is_missing({**FULL, **change}), words, change)

	def test_the_sheet_shows_no_code_of_ours_as_the_brands(self):
		rows = sheet([({**FULL, "item_code": "ABC-V1"}, ["Code", "Price"])])
		self.assertEqual(dict(zip(rows[0], rows[1])), {"Product": "Bench", "Size (cm)": "10 x 20 x 30", "Our number": "ABC-V1", "Code": "", "HSN": "94016100",
		                                             "Please confirm": "Code, Price", "Note": ""})

	def test_what_stops_an_order(self):
		items = {"ABC-V1": {"lantav_id": "ABC-V1", "lantav_supply_status": "Orderable"}, "D": {"lantav_id": "x", "lantav_supply_status": "Doubt"},
		         "OK": {"lantav_id": "y", "lantav_supply_status": "Orderable"}}
		rows = [{"item_code": "ABC-V1", "item_name": "Bench"}, {"item_code": "D", "rate": 5}, {"item_code": "OK", "rate": 5}, {"item_code": "OK", "is_free_item": 1},
		        {"item_code": "OK", "price_list_rate": 5, "rate": 0}, {"item_code": "Delivery", "rate": 0}]
		self.assertEqual(lines_that_stop(rows, items, True), [("Bench", "the code is to be confirmed and the price is to be confirmed"), ("D", "the code is not sure")])
		self.assertEqual(lines_that_stop([{"item_code": "OK", "item_name": "Bench"}], items, True), [("Bench", "the price is to be confirmed")])
		self.assertEqual(lines_that_stop([{"item_code": "OK"}], items, False), [])