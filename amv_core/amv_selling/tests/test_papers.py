"""The paper for the brand and our own copy, without a database. Made-up products."""

import unittest

from amv_core.amv_selling.papers import to_ask, with_remarks
from amv_core.amv_selling.quotation_rows import arrange_rows

KNOWN = {"lantav_supply_status": "Orderable", "lantav_price_status": "Price list", "gst_hsn_code": "9403", "lantav_hsn_status": "Provisional", "image": "/files/a.png", "basic_rate": 10, "mrp_rate": 15}


def item(code, **more):
	return {**KNOWN, "item_code": code, "lantav_id": f"ID-{code}", "item": code, **more}


INFO = {x["item_code"]: x for x in (
	item("SOFA"),
	item("BODY", list_words="Body 2dr Oak", list_name="Price list", catalogue_words="The range", catalogue_name="Catalogue"),
	item("DOORS", lantav_variant="part: doors", image="", lantav_note="size to be confirmed", list_words="Doors", list_name="Price list", catalogue_words="The range", catalogue_name="Catalogue"),
	item("NEW", basic_rate=0, mrp_rate=0, item="NEW", lantav_id="NEW", lantav_supply_status="Ask Interio", lantav_price_status="On request"),
	item("ARM", lantav_note="not quoted until the brand confirms: Are the arms included?", lantav_hsn_status="Estimated"),
)}


def row(code, rate=10, **more):
	return {"item_code": code, "item_name": code, "rate": rate, "qty": 1, "amount": rate, "brand": "Maker", **more}


WARDROBE = [row(c, lantav_set="w", lantav_set_name="Wardrobe", lantav_set_qty=1) for c in ("BODY", "DOORS")]


class TestPapers(unittest.TestCase):
	def test_only_what_is_open_is_asked(self):
		rows = [row("SOFA"), *WARDROBE, row("NEW", 0), *[{**r, "lantav_set": "again"} for r in WARDROBE], row("DELIVERY")]
		out = to_ask(arrange_rows(rows, INFO, ours=True), INFO)
		self.assertEqual([(p["no"], p["name"]) for p in out], [(1, "Wardrobe"), (2, "NEW")])  # known ones and a repetition are left out
		body, doors = out[0]["lines"]
		self.assertEqual((body["questions"], doors["questions"]), ([], ["What is the size (W x D x H)?"]))  # a part without a question stands there too
		self.assertEqual((body["cpl"], body["mrp"], body["listed"], doors["listed"]), (10, 15, "Body 2dr Oak", "Doors"))
		self.assertEqual((out[0]["list"]["names"], out[0]["catalogue"], out[0]["brief"]["names"]), (["Price list"], {"names": ["Catalogue"], "words": ["The range"]}, []))
		self.assertEqual((out[1]["single"]["code"], out[1]["single"]["in_list"], out[1]["single"]["questions"]), ("No code", False, ["What is the code?", "What is the price?"]))
		self.assertEqual(to_ask(arrange_rows([row("SOFA")], INFO, ours=True), INFO), [])

	def test_not_in_a_paper_is_said_only_when_the_papers_came(self):
		came = lambda info: [(p["came"], [x["came"] for x in ([p["single"]] if p["single"] else p["lines"])]) for p in to_ask(arrange_rows([*WARDROBE, row("NEW", 0)], info, ours=True), info)]
		self.assertEqual(came(INFO), [(True, [True, True]), (False, [False])])
		half = {**INFO, "BODY": item("BODY"), "NEW": {**INFO["NEW"], "brief_name": "Brief"}}
		self.assertEqual(came(half), [(True, [True, True]), (True, [True])])  # the feed tells of all parts together: the part it says nothing about stands in no paper

	def test_a_product_without_a_picture_asks_for_it_once(self):
		bed = lambda **more: arrange_rows([row(c, lantav_set="b", lantav_set_name="Bed", lantav_set_qty=1, **more) for c in ("BODY", "ARM")], INFO, ours=True)
		known = {**INFO, "ARM": item("ARM", lantav_variant="part: arm", image=""), "BODY": item("BODY", lantav_variant="part: body", image="")}
		(asked,), (ours,) = to_ask(bed(), known), with_remarks(bed(), known)
		self.assertEqual((asked["asked"], [x["questions"] for x in asked["lines"]], ours["remarks"]), (["Please send a picture."], [[], []], ["Please send a picture."]))
		self.assertEqual(to_ask(bed(image="a.png"), known), [])
		alone = {**INFO, "SOFA": item("SOFA", image="")}
		self.assertEqual([(p["asked"], p["single"]["questions"]) for p in to_ask(arrange_rows([row("SOFA")], alone, ours=True), alone)], [([], ["Please send a picture."])])
		self.assertEqual([p["no_picture"] for p in arrange_rows([row("SOFA"), row("SOFA", image="a.png"), row("DELIVERY")], INFO)], [True, False, False])

	def test_our_copy_tells_everything(self):
		sofa, arm, new, other = with_remarks(arrange_rows([row("SOFA"), row("ARM"), row("NEW", 0), row("DELIVERY")], INFO, ours=True), INFO)
		self.assertEqual((sofa["single"]["remarks"], sofa["single"]["hsn"], sofa["not_final"]), ([], "HSN 9403", False))
		self.assertEqual((arm["single"]["remarks"][:2], arm["single"]["hsn"], arm["not_final"]), (["The price is not final", "What is the HSN code?"], "HSN 9403 (estimated)", True))
		self.assertEqual((arm["single"]["rate"], new["single"]["code"]), (10, "No code, our number NEW"))
		self.assertEqual((other["single"]["remarks"], other["single"]["hsn"]), ([], ""))  # not from the PIM
