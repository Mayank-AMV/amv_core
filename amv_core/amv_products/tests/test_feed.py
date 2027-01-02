"""AMV Products - the two doors against this site's real ERPNext. Every test is rolled back, so no record stays.

The database tests run ONLY on a site marked as sandbox (site setting lantav_site_kind); elsewhere they are skipped.
"""

import base64
import os
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_ai_approvals.constants import SITE_KIND_KEY
from amv_core.amv_products import notes, products
from amv_core.amv_products.feed import is_used, receive_facts, receive_item, take, take_facts
from amv_core.amv_products.rules import FeedError
from amv_core.amv_products.setup.item_fields import ROLES, item_fields
from amv_core.amv_products.store import PRODUCT

ID = "ZZ-AMVTEST-V1"
CODE = "ZZ-AMVTEST-CODE"


def line(**changes):
	"""The half from the PIM."""
	return {
		"lantav_id": ID, "item_code": CODE, "item_name": "ZZ AMV test bench", "item_group": "ZZ AMV test group",
		"brand": "ZZ AMV test brand", "lantav_kind": "Fixed", "lantav_division": "ZZ division", "lantav_category": "ZZ category",
		"lantav_product": "ZZ AMV bench", "lantav_variant": "small bench", "lantav_colour": "Red", **changes,
	}


def facts(**changes):
	"""The half from the price list."""
	return {
		"lantav_id": ID, "stock_uom": "Nos", "gst_hsn_code": "94016100", "lantav_hsn_status": "Provisional",
		"lantav_supply_status": "Orderable", "lantav_price_status": "Price list", "lantav_source_note": "test",
		"prices": [{"kind": "basic", "rate": 100, "valid_from": "2026-11-04"}, {"kind": "mrp", "rate": 118, "valid_from": "2026-11-04"}],
		**changes,
	}


def both(rate, valid_from):
	return [{"kind": "basic", "rate": rate, "valid_from": valid_from}, {"kind": "mrp", "rate": round(rate * 1.18, 2), "valid_from": valid_from}]


def basic(rate, valid_from):
	return [{"kind": "basic", "rate": rate, "valid_from": valid_from}]


class ProductTest(UnitTestCase):
	"""A test product that is gone again after each test."""

	def setUp(self):
		if frappe.conf.get(SITE_KIND_KEY) != "sandbox":
			self.skipTest("only on the sandbox")
		self.assertFalse(frappe.db.exists(PRODUCT, ID) or frappe.db.exists("Item", {"lantav_id": ID}), "a test product was left behind")
		# the test HSN carries 18 % here, whatever tax rules the site's HSN records have (TestGstRates reads the real ones)
		gst = patch.object(products, "_gst_rates", lambda codes: {c: [18.0] for c in codes if c})
		gst.start()
		self.addCleanup(gst.stop)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.clear_cache(doctype="Item")

	def product(self, *fields):
		return frappe.db.get_value(PRODUCT, ID, list(fields)) if len(fields) > 1 else frappe.db.get_value(PRODUCT, ID, fields[0])

	def value(self, field, item=CODE):
		return frappe.db.get_value("Item", item, field)

	def rates(self, item=CODE):
		return sorted(frappe.get_all("Item Price", filters={"item_code": item, "price_list": "Standard Selling"}, pluck="price_list_rate"))

	def approved(self):
		take(line())
		take_facts(facts())
		self.assertEqual(products.approve([ID]), {"approved": [ID], "refused": []})


class TestSetup(UnitTestCase):
	def test_fields_are_there(self):
		meta = frappe.get_meta("Item")
		for f in item_fields():
			self.assertTrue(meta.has_field(f["fieldname"]), f["fieldname"])
		self.assertEqual(meta.get_field("lantav_id").unique, 1)
		self.assertTrue(frappe.db.exists("Price List", "MRP"))

	def test_feed_roles_have_no_right_on_any_record(self):
		for role in ROLES:
			self.assertTrue(frappe.db.exists("Role", role), role)
			self.assertEqual(frappe.get_all("DocPerm", filters={"role": role}), [], role)
			self.assertEqual(frappe.get_all("Custom DocPerm", filters={"role": role}, pluck="parent"), [], role)

	def test_other_roles_kept_their_rights(self):
		for doctype in ("Item", "Item Price", "Item Group", "Brand"):
			table = "Custom DocPerm" if frappe.db.exists("Custom DocPerm", {"parent": doctype}) else "DocPerm"
			self.assertTrue(frappe.get_all(table, filters={"parent": doctype, "write": 1}), doctype)


class TestFromThePim(ProductTest):
	def test_waits_without_hsn_and_makes_no_item(self):
		r = take(line())
		self.assertEqual((r["result"], r["item"], r["flags"]), ("made", None, []))
		self.assertEqual(self.product("lantav_approval", "to_decide", "gst_hsn_code"), ("Waiting", 1, None))
		self.assertFalse(frappe.db.exists("Item", CODE))
		self.assertFalse(frappe.db.exists("Brand", "ZZ AMV test brand"))
		self.assertEqual(take(line())["result"], "unchanged")
		self.assertEqual(take(line(item_name="ZZ AMV other name"))["result"], "changed")
		self.assertEqual(self.product("item_name"), "ZZ AMV other name")

	def test_hsn_price_and_approval_cannot_slip_in(self):
		for extra in ({"gst_hsn_code": "94016100"}, {"prices": []}, {"lantav_approval": "Approved"}, {"disabled": 0}, {"item": "x"}):
			self.assertRaises(FeedError, take, line(**extra))

	def test_code_arrives_later(self):
		take(line(item_code=ID))
		take_facts(facts())
		self.assertEqual(products.approve([ID], "confirm")["approved"], [ID])
		row = frappe.new_doc("Quotation Item")  # on a quotation already: the code still takes the place of our own number
		row.update({"parent": "ZZ-AMVTEST", "parenttype": "Quotation", "parentfield": "items", "item_code": ID})
		row.db_insert()
		r = take(line())
		self.assertEqual(frappe.db.get_value("Quotation Item", row.name, "item_code"), CODE)
		self.assertEqual(r["item"], CODE)
		self.assertFalse(frappe.db.exists("Item", ID))
		self.assertEqual((self.value("item_code"), self.value("lantav_id"), self.value("disabled")), (CODE, ID, 0))
		self.assertEqual(self.product("item", "item_code"), (CODE, CODE))
		self.assertEqual(self.rates(), [100])

	def test_one_code_for_one_product(self):
		take(line())
		self.assertRaises(FeedError, take, line(lantav_id=ID + "-2"))

	def test_our_name_follows_and_a_document_keeps_its_copy(self):
		self.approved()
		take(line(item_name="ZZ AMV second name"))
		self.assertEqual(self.value("item_name"), "ZZ AMV second name")
		self.assertFalse(is_used(CODE))
		row = frappe.new_doc("Quotation Item")
		row.update({"parent": "ZZ-AMVTEST", "parenttype": "Quotation", "parentfield": "items", "item_code": CODE, "item_name": "ZZ AMV second name"})
		row.db_insert()
		self.assertTrue(is_used(CODE))
		r = take(line(item_name="ZZ AMV third name", lantav_colour="Blue"))
		self.assertEqual((r["changes"], len(r["flags"])), (["item_name", "lantav_colour"], 0))
		self.assertEqual((self.value("item_name"), self.product("item_name")), ("ZZ AMV third name",) * 2)
		self.assertEqual(frappe.db.get_value("Quotation Item", row.name, "item_name"), "ZZ AMV second name")
		self.assertEqual(self.value("lantav_colour"), "Blue")
		r = take(line(item_name="ZZ AMV third name", lantav_colour="Blue", item_group="ZZ AMV other group", lantav_range="ZZ range"))  # the type and the range still follow
		self.assertEqual((r["changes"], r["flags"]), (["item_group", "lantav_range"], []))
		self.assertEqual((self.value("item_group"), self.value("lantav_range"), self.product("lantav_range")), ("ZZ AMV other group", "ZZ range", "ZZ range"))

	def test_the_owners_switch_is_never_touched(self):
		self.approved()
		products.switch_off(ID, "not sold any more")
		take(line(item_name="ZZ AMV other name"))
		take_facts(facts(gst_hsn_code="94017100"))
		self.assertEqual((self.value("disabled"), self.product("lantav_approval")), (1, "Switched off"))


PNG = b"\x89PNG\r\n\x1a\n" + b"ZZ AMV test picture "


def picture(n):
	return {"name": f"ZZ-AMVTEST-pic-{n}.png", "data": base64.b64encode(PNG + str(n).encode()).decode()}


class TestPicture(ProductTest):
	"""owner 22 Dec 2026 "Add pictures first": the line's main picture from the PIM"""

	def picture_url(self):
		url = self.product("image")
		if url:  # the picture file is on disk, which the rollback does not undo: it goes when the test ends
			self.addCleanup(lambda: os.path.exists(path := frappe.get_site_path("public", url.lstrip("/"))) and os.remove(path))
		return url

	def test_kept_shown_and_given_to_the_item(self):
		r = take(line(image=picture(1)))
		first = self.picture_url()
		self.assertEqual(r["result"], "made")
		self.assertTrue(first and first.startswith("/files/"), first)
		self.assertEqual(take(line(image=picture(1)))["result"], "unchanged")  # the same picture again: nothing
		self.assertEqual(take(line())["result"], "unchanged")  # a line sent without a picture keeps the one it has
		take_facts(facts())
		self.assertEqual(products.approve([ID]), {"approved": [ID], "refused": []})
		self.assertEqual(self.value("image"), first)  # the item got the picture on approval
		r = take(line(image=picture(2)))
		second = self.picture_url()
		self.assertEqual((r["result"], r["changes"]), ("changed", ["image"]))
		self.assertNotEqual(second, first)
		self.assertEqual(self.value("image"), second)  # an item that exists follows the PIM's picture
		self.assertTrue(frappe.db.exists("File", {"file_url": first}))  # the older picture's file stays

	def test_a_wrong_picture_refuses_the_line(self):
		self.assertRaises(FeedError, take, line(image={"name": "ZZ.png", "data": base64.b64encode(b"GIF89a").decode()}))
		self.assertFalse(frappe.db.exists(PRODUCT, ID))


class TestHsnAndPrices(ProductTest):
	def test_they_wait_on_the_product(self):
		self.assertRaises(FeedError, take_facts, facts())  # not in AMV Products yet
		take(line())
		self.assertEqual(take_facts(facts())["result"], "changed")
		self.assertEqual(self.product("gst_hsn_code", "basic_rate", "mrp_rate"), ("94016100", 100, 118))
		self.assertFalse(frappe.db.exists("Item", CODE))
		self.assertEqual((take_facts(facts())["result"], take(line())["result"]), ("unchanged", "unchanged"))
		take_facts(facts(gst_hsn_code="", lantav_hsn_status=""))
		self.assertEqual(self.product("gst_hsn_code"), "94016100")

	def test_change_of_an_approved_product_waits(self):
		self.approved()
		self.assertEqual(self.product("to_decide"), 0)
		r = take_facts(facts(gst_hsn_code="94017100", prices=both(110, "2026-12-01")))
		self.assertIn("HSN 94016100 -> 94017100", r["waiting"])
		self.assertIn("Price 100.00 -> 110.00 from 2026-12-01", r["waiting"])
		self.assertEqual((self.value("gst_hsn_code"), self.rates(), self.product("to_decide")), ("94016100", [100], 1))
		self.assertEqual(take_facts(facts(gst_hsn_code="94017100", prices=both(110, "2026-12-01")))["result"], "unchanged")
		page = products.overview("ZZ AMV test group")["lists"]["change"]["rows"]
		self.assertEqual([(x.name, x.gst_hsn_code, x.basic, x.reasons) for x in page], [(ID, "94017100", 110, [])])
		self.assertEqual((products.approve([ID])["approved"], products.approve([ID], "confirm")["approved"]), ([], []))
		self.assertEqual(products.approve([ID], "change")["approved"], [ID])
		self.assertEqual((self.value("gst_hsn_code"), self.rates(), self.product("to_decide")), ("94017100", [100, 110], 0))

	def test_a_change_taken_back_waits_no_more(self):
		self.approved()
		take_facts(facts(prices=basic(110, "2026-12-01")))
		self.assertEqual(self.product("to_decide"), 1)
		take_facts(facts())
		self.assertEqual((self.product("to_decide"), self.rates()), (0, [100]))

	def test_a_new_price_that_cannot_be_right_is_never_approved(self):
		self.approved()
		take_facts(facts(prices=basic(11, "2026-12-01")))
		self.assertEqual([x.name for x in products.overview("ZZ AMV test group")["lists"]["error"]["rows"]], [ID])
		self.assertEqual((products.approve([ID], "change")["approved"], self.rates()), ([], [100]))

	def test_first_price_comes_later(self):
		take(line())
		take_facts(facts(lantav_price_status="On request", prices=[]))
		self.assertEqual(products.approve([ID], "confirm")["approved"], [ID])
		self.assertEqual((self.rates(), self.value("lantav_price_status")), ([], "On request"))
		take_facts(facts())
		self.assertEqual(products.approve([ID], "change")["approved"], [ID])
		self.assertEqual((self.rates(), self.value("lantav_price_status"), self.product("to_decide")), ([100], "Price list", 0))

	def test_older_price_list_is_flagged(self):
		take(line())
		take_facts(facts())
		self.assertEqual(len(take_facts(facts(prices=basic(90, "2026-01-01")))["flags"]), 1)
		self.assertEqual(self.product("basic_rate"), 100)

	def test_a_bad_line_does_not_stop_the_others(self):
		take(line())
		r = receive_facts([facts(gst_hsn_code="99999999"), facts(lantav_id="ZZ-AMVTEST-NOT-THERE"), "x", facts()])
		self.assertEqual([x["result"] for x in r], ["refused", "refused", "refused", "changed"])
		self.assertEqual(frappe.db.count(notes.LOG, {"lantav_id": ID, "kind": notes.REFUSED, "status": "Open"}), 0)
		self.assertEqual(frappe.db.count(notes.LOG, {"lantav_id": "ZZ-AMVTEST-NOT-THERE", "status": "Open"}), 1)
		self.assertRaises(frappe.ValidationError, receive_facts, [])

	def test_strangers_are_refused(self):
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, receive_item, line())
		self.assertRaises(frappe.PermissionError, receive_facts, [facts()])
