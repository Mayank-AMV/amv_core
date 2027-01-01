"""AMV Stock - goods from a bill to their location on this site's real ERPNext. Sandbox only; every test is rolled back, so no goods move."""

import json

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_ai_approvals.ai_requests import ai_user
from amv_core.amv_buying import bill
from amv_core.amv_buying.tests.test_bill import BillTest
from amv_core.amv_products.tests.test_feed import CODE, ID
from amv_core.amv_stock import changes, stock
from amv_core.amv_stock import stock_rules as rules

MADE = rules.single(ID)


class TestSetup(UnitTestCase):
	def test_every_company_has_the_locations(self):
		for company in frappe.get_all("Company", filters={"is_group": 0}, pluck="name"):
			self.assertEqual(set(changes.places(company)), {rules.NEW_ARRIVALS, *rules.PLACES}, company)

	def test_pages_are_there_and_read(self):
		for page in ("new-arrivals", "inventory"):
			doc = frappe.get_doc("Page", page)
			doc.load_assets()
			self.assertIn("amv_stock.draw_", doc.script)
			self.assertNotIn("{% include", doc.script)

	def test_what_is_here_now_can_be_shown(self):
		self.assertEqual({r["kind"] for r in stock.arrivals()["rows"]} - {"make", "ready", "assign", "wait"}, set())
		self.assertEqual(stock.inventory()["wrong"], [])


class StockTest(BillTest):
	def setUp(self):
		super().setUp()
		doc = self.pdf(self.draft())
		bill.approve(doc.name, str(doc.modified))
		frappe.defaults.set_user_default("Company", self.company.name)
		self.at = changes.places(self.company.name)

	def count(self, place):
		return frappe.db.get_value("Bin", {"item_code": CODE, "warehouse": self.at[place]}, "actual_qty") or 0

	def mine(self, rows):
		return next((r for r in rows if r["key"] == ID), None)

	def ai_change(self, pieces=2):
		frappe.set_user(ai_user())
		try:
			return frappe.get_doc({"doctype": changes.CHANGE, "kind": rules.ARRIVAL, "company": self.company.name, "status": rules.APPROVED, "rows": [
				{"made": json.dumps(MADE), "pieces": pieces, "from_place": self.at[rules.NEW_ARRIVALS], "to_place": self.at[rules.DISPLAY], "product_name": "whatever it sends"}]}).insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")


class TestOwner(StockTest):
	def test_place_move_and_show(self):
		row = self.mine(stock.arrivals()["rows"])
		self.assertEqual((row["kind"], row["pieces"], row["bills"]), ("ready", 3, ["ZZ-AMVTEST-BILL"]))
		stock.place(json.dumps([{"made": row["made"], "to": rules.WAREHOUSE, "pieces": 2}, {"made": row["made"], "to": rules.DISPLAY, "pieces": 1}]))
		self.assertEqual([self.count(p) for p in (rules.NEW_ARRIVALS, rules.WAREHOUSE, rules.DISPLAY)], [0, 2, 1])
		self.assertIsNone(self.mine(stock.arrivals()["rows"]))
		stock.move(json.dumps(row["made"]), 1, rules.WAREHOUSE, rules.SAMPLES[0])
		line = self.mine(stock.inventory()["lines"])
		self.assertEqual({p: v["qty"] for p, v in line["places"].items()}, {rules.WAREHOUSE: 1, rules.DISPLAY: 1, rules.SAMPLES[0]: 1})
		self.assertEqual((round(sum(v["cost"] for v in line["places"].values()), 2), round(sum(v["gst"] for v in line["places"].values()), 2), line["mrp"]), (251.10, 45.20, 118))
		self.assertEqual([h["bill"] for h in line["history"]], ["ZZ-AMVTEST-BILL"])

	def test_not_more_than_there_is(self):
		self.refused("only 3", stock.place, json.dumps([{"made": MADE, "to": rules.DISPLAY, "pieces": 4}]))
		self.refused("not possible", stock.place, json.dumps([{"made": MADE, "to": "Shop", "pieces": 1}]))

	def test_taken_back(self):
		done = stock.place(json.dumps([{"made": MADE, "to": rules.DISPLAY, "pieces": 3}]))
		doc = frappe.get_doc(changes.CHANGE, done["name"])
		entry = frappe.get_doc("Stock Entry", doc.stock_entry)
		self.refused("belongs to", entry.cancel)
		doc.cancel()
		self.assertEqual((self.count(rules.NEW_ARRIVALS), self.count(rules.DISPLAY)), (3, 0))

	def test_cost_is_hidden_from_sales(self):
		stock.place(json.dumps([{"made": MADE, "to": rules.DISPLAY, "pieces": 3}]))
		lines = json.dumps(stock.page_of(stock.inventory()["lines"], [], [], False, [], False))
		self.assertNotIn('"cost"', lines)
		self.assertNotIn('"gst"', lines)


class TestAI(StockTest):
	def test_the_ai_prepares_and_the_owner_approves(self):
		doc = self.ai_change()
		self.assertEqual((doc.docstatus, doc.status, doc.rows[0].line_key), (0, rules.WAITING, ID))
		self.assertNotEqual(doc.rows[0].product_name, "whatever it sends")
		self.assertEqual(self.count(rules.DISPLAY), 0)
		page = stock.arrivals()
		self.assertEqual(self.mine(page["rows"])["pieces"], 1)  # what waits is not offered again
		view = stock.change_view(doc.name)
		self.assertEqual((view["lines"][0]["from"], view["lines"][0]["to"], view["may_decide"]), (rules.NEW_ARRIVALS, [[rules.DISPLAY, 2]], 1))
		stock.approve(doc.name, view["modified"])
		self.assertEqual((self.count(rules.DISPLAY), frappe.db.get_value(changes.CHANGE, doc.name, "status")), (2, rules.APPROVED))

	def test_the_ai_never_books(self):
		doc = self.ai_change()
		frappe.set_user(ai_user())
		doc.flags.ignore_permissions = True
		self.refused("the AI may not", doc.submit)
		self.refused("the AI may not", frappe.delete_doc, changes.CHANGE, doc.name, ignore_permissions=True)
		self.assertRaises(frappe.PermissionError, stock.approve, doc.name, str(doc.modified))
		frappe.set_user("Administrator")
		self.assertEqual(self.count(rules.DISPLAY), 0)

	def test_sent_back_is_not_approved(self):
		doc = self.ai_change()
		stock.send_back(doc.name, str(frappe.db.get_value(changes.CHANGE, doc.name, "modified")), "Warehouse, not Display")
		self.refused("sent back", frappe.get_doc(changes.CHANGE, doc.name).submit)
