"""AMV Products - the feed against this site's real ERPNext. Every test is rolled back, so no record stays.

The database tests run ONLY on a site marked as sandbox (site setting lantav_site_kind); elsewhere they are skipped.
"""

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_core.setup.constants import SITE_KIND_KEY
from amv_core.amv_products.feed import is_used, receive_item, take
from amv_core.amv_products.rules import FeedError
from amv_core.amv_products.setup.item_fields import NEVER, READS, ROLE, item_fields

ID = "ZZ-AMVTEST-V1"


def line(**changes):
	return {
		"lantav_id": ID, "item_code": ID, "item_name": "ZZ AMV test bench", "item_group": "ZZ AMV test group",
		"brand": "ZZ AMV test brand", "stock_uom": "Nos", "gst_hsn_code": "94016100", "lantav_hsn_status": "Estimated",
		"lantav_supply_status": "Ask Interio", "lantav_price_status": "Price list", "lantav_source_note": "test",
		"lantav_kind": "Fixed", "lantav_division": "ZZ division", "lantav_category": "ZZ category", "lantav_product": "ZZ AMV bench",
		"lantav_variant": "small bench", "lantav_colour": "Red",
		"prices": [{"kind": "basic", "rate": 100, "valid_from": "2026-11-04"}, {"kind": "mrp", "rate": 118, "valid_from": "2026-11-04"}],
		**changes,
	}


class TestSetup(UnitTestCase):
	def test_fields_are_there(self):
		meta = frappe.get_meta("Item")
		for f in item_fields():
			self.assertTrue(meta.has_field(f["fieldname"]), f["fieldname"])
		self.assertEqual(meta.get_field("lantav_id").unique, 1)
		self.assertTrue(frappe.db.exists("Price List", "MRP"))

	def test_role_only_reads(self):
		for doctype in READS:
			rows = frappe.get_all("Custom DocPerm", filters={"parent": doctype, "role": ROLE}, fields=["read", *NEVER])
			self.assertEqual(len(rows), 1, doctype)
			self.assertEqual(rows[0].read, 1, doctype)
			for right in NEVER:
				self.assertFalse(rows[0].get(right), f"{doctype}: {right}")
		others = frappe.get_all("Custom DocPerm", filters={"role": ROLE, "parent": ("not in", READS)}, pluck="parent")
		self.assertEqual(others, [])

	def test_other_roles_kept_their_rights(self):
		for doctype in READS:
			self.assertTrue(frappe.get_all("Custom DocPerm", filters={"parent": doctype, "write": 1}), doctype)


class TestFeed(UnitTestCase):
	def setUp(self):
		if frappe.conf.get(SITE_KIND_KEY) != "sandbox":
			self.skipTest("only on the sandbox")
		self.assertFalse(frappe.db.exists("Item", {"lantav_id": ID}), "a test item was left behind")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.clear_cache(doctype="Item")

	def value(self, field, item=ID):
		return frappe.db.get_value("Item", item, field)

	def put_on_a_document(self, item=ID):
		row = frappe.new_doc("Quotation Item")
		row.update({"parent": "ZZ-AMVTEST", "parenttype": "Quotation", "parentfield": "items", "item_code": item})
		row.db_insert()

	def test_made_disabled_then_unchanged(self):
		r = take(line())
		self.assertEqual((r["result"], r["item"], r["flags"]), ("made", ID, []))
		self.assertEqual(self.value("disabled"), 1)
		self.assertEqual(frappe.db.count("Item Price", {"item_code": ID}), 2)
		r = take(line())
		self.assertEqual((r["result"], r["changes"], r["flags"]), ("unchanged", [], []))
		self.assertEqual(frappe.db.count("Item Price", {"item_code": ID}), 2)

	def test_owner_switch_is_never_touched(self):
		take(line())
		frappe.db.set_value("Item", ID, "disabled", 0)
		take(line(item_name="ZZ AMV other name"))
		self.assertEqual(self.value("disabled"), 0)
		self.assertRaises(FeedError, take, line(disabled=0))

	def test_code_arrives_later(self):
		take(line())
		r = take(line(item_code="ZZ-AMVTEST-CODE", lantav_supply_status="Orderable"))
		self.assertEqual(r["item"], "ZZ-AMVTEST-CODE")
		self.assertFalse(frappe.db.exists("Item", ID))
		self.assertEqual(self.value("item_code", "ZZ-AMVTEST-CODE"), "ZZ-AMVTEST-CODE")
		self.assertEqual(self.value("lantav_id", "ZZ-AMVTEST-CODE"), ID)
		self.assertEqual(self.value("disabled", "ZZ-AMVTEST-CODE"), 1)
		self.assertEqual(frappe.db.count("Item Price", {"item_code": "ZZ-AMVTEST-CODE"}), 2)

	def test_used_item_is_flagged(self):
		take(line())
		self.assertFalse(is_used(ID))
		self.put_on_a_document()
		self.assertTrue(is_used(ID))
		r = take(line(item_name="ZZ AMV other name"))
		self.assertEqual((r["result"], len(r["flags"])), ("unchanged", 1))
		self.assertEqual(self.value("item_name"), "ZZ AMV test bench")

	def test_new_price_is_a_new_row(self):
		take(line())
		r = take(line(prices=[{"kind": "basic", "rate": 110, "valid_from": "2027-01-01"}]))
		self.assertEqual(r["result"], "changed")
		rows = frappe.get_all("Item Price", filters={"item_code": ID, "price_list": "Standard Selling"}, pluck="price_list_rate")
		self.assertEqual(sorted(rows), [100, 110])

	def test_confirmed_hsn_stays(self):
		take(line())
		frappe.db.set_value("Item", ID, {"lantav_hsn_status": "Confirmed", "gst_hsn_code": "94017100"})
		r = take(line())
		self.assertEqual((self.value("gst_hsn_code"), len(r["flags"])), ("94017100", 1))

	def test_unknown_hsn_leaves_nothing(self):
		self.assertRaises(FeedError, take, line(gst_hsn_code="99999999"))
		self.assertFalse(frappe.db.exists("Item", ID))

	def test_stranger_is_refused(self):
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, receive_item, line())
