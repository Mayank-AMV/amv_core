"""Versions of a quotation, played through on this site and taken back at the end: nothing stays."""

import re

import frappe
from frappe.tests import UnitTestCase
from frappe.utils import add_days, nowdate

from amv_core.amv_selling.quotation_print import FORMAT, QUOTATION
from amv_core.amv_selling.versions import about, amv_quotation_version, next_version, revise

POINT = "amv_test_versions"


class TestVersions(UnitTestCase):
	def setUp(self):
		name = frappe.db.get_value(QUOTATION, {"docstatus": ["<", 2], "discount_amount": 0}, "name", order_by="creation desc")
		if not name:
			self.skipTest("no quotation on this site yet")
		self.count = frappe.db.count(QUOTATION)
		frappe.db.savepoint(POINT)
		self.addCleanup(self.take_back)
		first = next_version(frappe.get_doc(QUOTATION, name))
		first.update({"amended_from": None, "transaction_date": add_days(nowdate(), -5), "valid_till": add_days(nowdate(), 10)})
		first.insert()
		first.submit()
		self.first = first.name

	def take_back(self):
		frappe.db.rollback(save_point=POINT)
		self.assertEqual(frappe.db.count(QUOTATION), self.count)

	def test_revise_twice(self):
		old = frappe.get_doc(QUOTATION, self.first)
		self.assertEqual(amv_quotation_version(old), 1)
		out = about(self.first)
		self.assertEqual((out["why"], out["may"], len(out["all"])), ("", True, 1))
		text = lambda name: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", frappe.get_print(QUOTATION, name, print_format=FORMAT)))
		self.assertNotIn("Version", text(self.first))  # now: ERPNext does not print it once it is closed
		second = frappe.get_doc(QUOTATION, revise(self.first))
		self.assertEqual((second.name, second.docstatus, second.amended_from), (f"{self.first}-1", 0, self.first))
		self.assertEqual(frappe.db.get_value(QUOTATION, self.first, "docstatus"), 2)
		self.assertEqual((str(second.transaction_date), str(second.valid_till)), (nowdate(), add_days(nowdate(), 15)))
		same = ("item_code", "qty", "rate", "price_list_rate", "discount_percentage", "lantav_set", "lantav_set_name")
		self.assertEqual([[r.get(k) for k in same] for r in second.items], [[r.get(k) for k in same] for r in old.items])
		self.assertEqual(second.grand_total, old.grand_total)
		self.assertRaises(frappe.ValidationError, revise, self.first)  # it has a newer version
		self.assertRaises(frappe.ValidationError, revise, second.name)  # still a draft
		second.submit()
		third = frappe.get_doc(QUOTATION, revise(second.name))
		self.assertEqual((third.name, amv_quotation_version(third)), (f"{self.first}-2", 3))
		self.assertEqual([x["name"] for x in about(self.first)["all"]], [self.first, second.name, third.name])
		self.assertIn("Version 3", text(third.name))

	def test_a_price_that_changed_is_told(self):
		second = frappe.get_doc(QUOTATION, revise(self.first))
		row = next((r for r in second.items if r.price_list_rate), None)
		price = row and frappe.db.get_value("Item Price", {"item_code": row.item_code, "price_list": second.selling_price_list, "selling": 1}, "name")
		if not price:
			self.skipTest("no price in the price list")
		before = [p["name"] for p in about(second.name)["prices"]]
		frappe.db.set_value("Item Price", price, "price_list_rate", row.price_list_rate + 100)
		told = {p["name"]: (p["was"], p["now"]) for p in about(second.name)["prices"]}
		self.assertNotIn(row.item_name, before)
		self.assertEqual(told[row.item_name], (row.price_list_rate, row.price_list_rate + 100))
