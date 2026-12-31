"""AMV Products - what is still to be confirmed, and what an order cannot have yet, without a database."""

from frappe.tests import UnitTestCase

from amv_core.amv_products.missing import lines_that_stop, not_in, sheet, what_is_missing
from amv_core.amv_products.questions import is_not_final, questions, remarks
from amv_core.amv_products.rules import FeedError, clean_sources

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
		listed = {"list_words": "Bench Oak 3str", "list_name": "Maker's price list, May 2026", "catalogue_name": "Maker's catalogue"}
		rows = sheet([({**FULL, **listed, "item_code": "ABC-V1"}, ["What is the code?", "What is the price?"])])
		self.assertEqual(dict(zip(rows[0], rows[1])), {"Product": "Bench", "Size (cm)": "10 x 20 x 30", "Our number": "ABC-V1", "Code": "", "HSN": "94016100",
		                                             "Please confirm": "What is the code? What is the price?", "Price list": "Bench Oak 3str (Maker's price list, May 2026)",
		                                             "Catalogue": "Maker's catalogue", "Brief": "No brief", "Note": ""})

	def test_not_in_a_paper_is_said_only_when_the_papers_came(self):
		papers = lambda **more: sheet([({**FULL, **more}, [])])[1][6:9]
		self.assertEqual(papers(), ["", "", ""])
		self.assertEqual(papers(brief_name="Brief"), ["Not in price list", "Not in catalogue", "Brief"])

	def test_questions(self):
		ask = lambda note="", **more: questions({**FULL, "lantav_note": note, **more})
		self.assertEqual((ask(), ask("picture shows another colour")), ([], []))
		self.assertEqual(ask("code to be confirmed; size to be confirmed", item_code="ABC-V1"), ["What is the code?", "What is the size (W x D x H)?"])
		self.assertEqual(ask('colour to be confirmed (price list: "fab C"); size to be confirmed', lantav_colour="Cream"),
		                 ["What is the size (W x D x H)?", 'Your price list says "fab C". Is the colour Cream?'])
		self.assertEqual((ask("colour to be confirmed", lantav_colour="glass top"), ask('colour to be confirmed (price list: "G.GREY")', lantav_colour="G. Grey")),
		                 (["What is the colour?"], ['Your price list says "G.GREY". Which colour is this?']))
		self.assertEqual(ask('colour to be confirmed (price list: "Blue + Me.Bl")', lantav_colour="Blue"), ['Your price list says "Blue + Me.Bl". Which colours are these?'])
		self.assertEqual(ask('colour and version to be confirmed: the price list says "V3 Cin"'), ['Your price list says "V3 Cin". Which colour and version is this?'])
		self.assertEqual(ask("colour to be confirmed, likely a black marble look: one or two; leg colour to be confirmed"),
		                 ["What is the colour? We think a black marble look.", "What is the leg colour?"])
		self.assertEqual(ask("confirm with Maker before ordering that the code is the complete sofa", lantav_supply_status="Doubt"), ["Please confirm that the code is the complete sofa."])
		self.assertEqual(ask("tailboard probably in this code: confirm with Maker before the order"), ["Tailboard probably in this code. Is this right?"])
		self.assertEqual((ask(lantav_price_status="Provisional", basic_rate=5), ask(image="")), (["Is this price right?"], ["Please send a picture."]))

	def test_a_product_the_brand_has_to_confirm_first(self):
		row = {**FULL, "basic_rate": 5, "lantav_note": "not quoted until Maker confirms: Are the arms included? Which pieces join?"}
		self.assertEqual(questions(row), ["Are the arms included?", "Which pieces join?"])
		self.assertEqual((is_not_final(row), remarks(row)[0], is_not_final(FULL)), (True, "The price is not final", False))
		self.assertEqual(lines_that_stop([{"item_code": "MAKER-1", "item_name": "Bench", "rate": 5}], {"MAKER-1": row}, True), [("Bench", "the brand has not confirmed it yet")])

	def test_sources(self):
		name, fields = clean_sources({"lantav_id": "ABC-V1", "list_words": " Bench  Oak ", "list_name": "List", "brief_name": "Brief"})
		self.assertEqual((name, fields["list_words"], fields["catalogue_name"], fields["brief_words"]), ("ABC-V1", "Bench Oak", "", ""))
		for wrong in ({"lantav_id": "A", "price": 1}, {"lantav_id": "A", "list_words": "x"}, {"lantav_id": "A", "list_name": 5}, "A"):
			self.assertRaises(FeedError, clean_sources, wrong)

	def test_not_in(self):
		self.assertEqual((not_in({}), not_in({"list_name": "List"}), not_in({"list_name": "L", "catalogue_name": "C", "brief_name": "B"})),
		                 (["No source data"], ["Not in catalogue", "No brief"], []))

	def test_what_stops_an_order(self):
		items = {"ABC-V1": {"lantav_id": "ABC-V1", "lantav_supply_status": "Orderable"}, "D": {"lantav_id": "x", "lantav_supply_status": "Doubt"},
		         "OK": {"lantav_id": "y", "lantav_supply_status": "Orderable"}}
		rows = [{"item_code": "ABC-V1", "item_name": "Bench"}, {"item_code": "D", "rate": 5}, {"item_code": "OK", "rate": 5}, {"item_code": "OK", "is_free_item": 1},
		        {"item_code": "OK", "price_list_rate": 5, "rate": 0}, {"item_code": "Delivery", "rate": 0}]
		self.assertEqual(lines_that_stop(rows, items, True), [("Bench", "the code is to be confirmed and the price is to be confirmed"), ("D", "the code is not sure")])
		self.assertEqual(lines_that_stop([{"item_code": "OK", "item_name": "Bench"}], items, True), [("Bench", "the price is to be confirmed")])
		self.assertEqual(lines_that_stop([{"item_code": "OK"}], items, False), [])