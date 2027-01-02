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
			self.assertEqual(set(changes.places(company)), set(rules.USES), company)
			self.assertEqual([(x["warehouse_name"], x["state"]) for x in changes.locations(company)], [("Karnal 118/4", "Haryana")], company)

	def test_pages_are_there_and_read(self):
		for page in ("new-arrivals", "inventory"):
			doc = frappe.get_doc("Page", page)
			doc.load_assets()
			self.assertIn("amv_stock.draw_", doc.script)
			self.assertNotIn("{% include", doc.script)

	def test_what_is_here_now_can_be_shown(self):
		self.assertEqual([r["name"] for r in stock.arrivals()["rows"] if r["pieces"] < 1], [])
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
		self.assertEqual((row["whole"], row["pieces"], row["bills"]), (1, 3, ["ZZ-AMVTEST-BILL"]))
		made = row["makes"][0]["made"]
		stock.place(json.dumps([{"made": made, "to": rules.WAREHOUSE, "pieces": 2}, {"made": made, "to": rules.DISPLAY, "pieces": 1}]))
		self.assertEqual([self.count(p) for p in (rules.NEW_ARRIVALS, rules.WAREHOUSE, rules.DISPLAY)], [0, 2, 1])
		self.assertIsNone(self.mine(stock.arrivals()["rows"]))
		stock.move(json.dumps([{"made": made, "pieces": 1, "from": rules.WAREHOUSE, "to": rules.SAMPLES[0]}]))
		line = self.mine(stock.inventory()["lines"])
		self.assertEqual({p: v["qty"] for p, v in line["places"].items()}, {rules.WAREHOUSE: 1, rules.DISPLAY: 1, rules.SAMPLES[0]: 1})
		self.assertEqual((round(sum(v["cost"] for v in line["places"].values()), 2), round(sum(v["gst"] for v in line["places"].values()), 2), line["mrp"]), (251.10, 45.20, 118))

	def test_a_sample_goes_and_comes_back(self):
		stock.place(json.dumps([{"made": MADE, "to": rules.WAREHOUSE, "pieces": 3}]))
		page, sample = stock.move_view(json.dumps([MADE])), rules.SAMPLES[1]
		self.assertEqual((page["places"], page["every"], page["unpriced"]), (list(rules.FOR_SALE), list(rules.PLACES), []))
		one = lambda at: json.dumps([{"made": MADE, "at": at}])
		stock.arrange(one({rules.WAREHOUSE: 3}), one({rules.WAREHOUSE: 2, sample: 1}))
		self.assertEqual((self.count(rules.WAREHOUSE), self.count(sample), stock.move_view(json.dumps([MADE]))["places"]), (2, 1, list(rules.PLACES)))
		stock.arrange(one({rules.WAREHOUSE: 2, sample: 1}), one({rules.WAREHOUSE: 3}))
		self.assertEqual((self.count(rules.WAREHOUSE), self.count(sample)), (3, 0))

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
		stock.place(json.dumps([{"made": MADE, "to": rules.DISPLAY, "pieces": 2}]))
		page = stock.inventory()
		self.assertEqual(self.mine(page["unassigned"])["places"][rules.NEW_ARRIVALS]["qty"], 1)
		lines = json.dumps(stock.page_of(page["lines"], [], False, page["unassigned"], False))
		self.assertNotIn('"cost"', lines)
		self.assertNotIn('"gst"', lines)


class TestLocation(StockTest):
	def second(self, state):
		top = frappe.db.get_value("Warehouse", {"company": self.company.name, "is_group": 1, "parent_warehouse": ("in", ("", None))}, "name")
		at = frappe.get_doc({"doctype": "Warehouse", "warehouse_name": "ZZ AMV second", "state": state, "company": self.company.name, "parent_warehouse": top, "is_group": 1}).insert().name
		for use in (rules.NEW_ARRIVALS, rules.DISPLAY):
			frappe.get_doc({"doctype": "Warehouse", "warehouse_name": f"ZZ AMV second {use}", "warehouse_type": use, "company": self.company.name, "parent_warehouse": at}).insert()
		return "ZZ AMV second · "

	def test_a_second_location_in_the_same_state(self):
		first, second = changes.FIRST_LOCATION["warehouse_name"] + rules.SEP, self.second("Haryana")
		page = stock.arrivals()
		self.assertEqual((self.mine(page["rows"])["at"], page["locations"]), (first + rules.NEW_ARRIVALS, [first[:-3], second[:-3]]))
		stock.place(json.dumps([{"made": MADE, "from": first + rules.NEW_ARRIVALS, "to": second + rules.DISPLAY, "pieces": 1}, {"made": MADE, "from": first + rules.NEW_ARRIVALS, "to": first + rules.WAREHOUSE, "pieces": 2}]))
		self.assertEqual({p: v["qty"] for p, v in self.mine(stock.inventory()["lines"])["places"].items()}, {second + rules.DISPLAY: 1, first + rules.WAREHOUSE: 2})

	def test_another_state_needs_an_invoice(self):
		first, second = changes.FIRST_LOCATION["warehouse_name"] + rules.SEP, self.second("Delhi")
		self.refused("same state", stock.place, json.dumps([{"made": MADE, "from": first + rules.NEW_ARRIVALS, "to": second + rules.DISPLAY, "pieces": 1}]))


def made_here():
	"""One product with parts of New arrivals goes to Display -> what it is; None when this site has none."""
	found = next(((r, m) for r in stock.arrivals()["rows"] for m in r["makes"] if m["pieces"] and len(m["made"]["sections"][0]) > 1 and not m["check"]), None)
	if found:
		stock.place(json.dumps([{"made": found[1]["made"], "from": found[0]["at"], "to": rules.DISPLAY, "pieces": 1}]))
	return found and found[1]["made"]


class TestDelivery(StockTest):
	"""With a product made from parts that lies in this sandbox; there is none before the first bill with parts is approved."""

	def setUp(self):
		super().setUp()
		made_here()
		line = next((x for x in stock.inventory()["lines"] if x["set"]), None)
		if not line:
			self.skipTest("no product made from parts on this site yet")
		self.key, self.parts, self.place = line["key"], line["parts"], next(iter(line["places"]))

	def pieces(self):
		page = stock.inventory()
		self.assertEqual(page["wrong"], [])
		return next((x["places"].get(self.place, {}).get("qty", 0) for x in page["lines"] if x["key"] == self.key), 0)

	def deliver(self, parts):
		customer = frappe.get_doc({"doctype": "Customer", "customer_name": "ZZ AMV stock test", "customer_type": "Individual"}).insert().name
		doc = frappe.get_doc({"doctype": "Delivery Note", "customer": customer, "company": self.company.name,
		                      "items": [{"item_code": p["code"], "qty": p["qty"], "rate": 100, "warehouse": self.at[self.place]} for p in parts]}).insert()
		doc.submit()
		return doc

	def test_it_leaves_with_the_delivery_and_comes_back(self):
		before = self.pieces()
		doc = self.deliver(self.parts)
		self.assertEqual(self.pieces(), before - 1)
		change = frappe.get_doc(changes.CHANGE, {"source_name": doc.name})
		self.assertEqual((change.kind, change.docstatus, change.stock_entry), (rules.SOLD, 1, None))
		self.refused("took these products along", change.cancel)
		doc.reload()
		doc.cancel()
		self.assertEqual(self.pieces(), before)

	def test_nobody_takes_products_off_as_delivered_by_hand(self):
		made = next(x["made"] for x in stock.inventory()["lines"] if x["key"] == self.key)
		self.refused("by a delivery", changes.record, rules.SOLD, [{"made": made, "pieces": 1, "from": self.place, "to": ""}])


class TestParts(StockTest):
	def test_taken_apart_and_made_again(self):
		made = made_here()
		if not made:
			self.skipTest("no product with parts in New arrivals on this site")
		here = lambda: {x["key"]: x["places"][rules.DISPLAY]["qty"] for x in stock.inventory()["lines"] if rules.DISPLAY in x["places"]}
		before, ids, sent = here(), made["sections"][0], json.dumps(made)
		page = stock.parts_of(sent, rules.DISPLAY)
		self.assertEqual((page["ids"], page["same"], page["missing"]), (ids, 1, []))
		done = stock.change(sent, json.dumps(ids[:1]), 1, rules.DISPLAY)
		self.assertEqual(here().get(rules.key_of(made), 0), before[rules.key_of(made)] - 1)
		self.assertEqual({i: here()[i] - before.get(i, 0) for i in ids}, dict(rules.pieces_of(made)))
		self.assertEqual(stock.change_view(done["name"])["lines"][0]["after"], "Single parts")
		stock.change(json.dumps(rules.single(ids[0])), json.dumps(ids), 1, rules.DISPLAY)
		self.assertEqual(here(), before)

	def test_split_into_parts_while_moving(self):
		made = made_here()
		if not made:
			self.skipTest("no product with parts in New arrivals on this site")
		ids, here = made["sections"][0], lambda place: {x["key"]: x["places"][place]["qty"] for x in stock.inventory()["lines"] if place in x["places"]}
		before, at = here(rules.DISPLAY), here(rules.SAMPLES[1]).get(ids[0], 0)
		done = stock.move(json.dumps([{"made": made, "pieces": 1, "from": rules.DISPLAY, "to": ""}, {"made": rules.single(ids[0]), "pieces": 1, "from": rules.DISPLAY, "to": rules.SAMPLES[1]}]))
		self.assertEqual((here(rules.DISPLAY).get(rules.key_of(made), 0), here(rules.SAMPLES[1])[ids[0]]), (before[rules.key_of(made)] - 1, at + 1))
		self.assertEqual([(x["apart"], x["part"]) for x in stock.change_view(done["name"])["lines"]], [(1, 0), (0, 1)])
		frappe.get_doc(changes.CHANGE, done["name"]).cancel()
		self.assertEqual(here(rules.DISPLAY), before)

	def test_the_window_move_takes_apart_and_puts_together(self):
		made = made_here()
		if not made:
			self.skipTest("no product with parts in New arrivals on this site")
		key, asked, W, D = rules.key_of(made), json.dumps([made]), rules.WAREHOUSE, rules.DISPLAY
		here = lambda: {(x["key"], p): v["qty"] for x in stock.inventory()["lines"] for p, v in x["places"].items()}
		side = lambda now: json.dumps([{"made": page["things"][k]["made"], "at": at} for k, at in now.items() if sum(at.values())])
		page, start = stock.move_view(asked), here()
		before = {x["key"]: dict(x["at"]) for x in page["now"]}
		after = {k: dict(at) for k, at in before.items()}
		after[key][D] -= 1
		for n, (i, q) in enumerate(rules.pieces_of(made).items()):  # the first part to Warehouse, the others stay as single parts
			at = after.setdefault(i, {})
			at[D if n else W] = at.get(D if n else W, 0) + q
		done = stock.arrange(side(before), side(after))
		self.assertEqual(here().get((key, D), 0), start[(key, D)] - 1)
		self.assertEqual([x["apart"] for x in stock.change_view(done["name"])["lines"]][:1], [1])
		page = stock.move_view(asked if before[key].get(D, 0) + before[key].get(W, 0) > 1 else json.dumps([rules.single(made["sections"][0][0])]))
		self.assertIn(key, page["options"])
		done = stock.arrange(side(after), side(before))
		self.assertEqual(here(), start)
		self.assertEqual([(x["joined"], x["to"]) for x in stock.change_view(done["name"])["lines"]][-1], (1, [[D, 1]]))
		self.assertEqual(stock.inventory()["wrong"], [])
		self.refused("No changes made", stock.arrange, side(before), side(before))
		self.refused("changed while", stock.arrange, side(after), side(before))
		frappe.get_doc(changes.CHANGE, done["name"]).cancel()
		self.assertEqual(here().get((key, D), 0), start[(key, D)] - 1)

	def test_made_complete_from_parts_in_two_places(self):
		made = made_here()
		if not made:
			self.skipTest("no product with parts in New arrivals on this site")
		ids, key = made["sections"][0], rules.key_of(made)
		here = lambda place: {x["key"]: x["places"][place]["qty"] for x in stock.inventory()["lines"] if place in x["places"]}
		before = here(rules.DISPLAY)
		stock.change(json.dumps(made), json.dumps(ids[:1]), 1, rules.DISPLAY)
		stock.move(json.dumps([{"made": rules.single(ids[0]), "pieces": 1, "from": rules.DISPLAY, "to": rules.WAREHOUSE}]))  # the body in Warehouse, its parts in Display
		done = stock.make(json.dumps(rules.single(ids[0])), json.dumps(ids), 1, rules.WAREHOUSE, rules.DISPLAY)
		self.assertEqual(here(rules.DISPLAY), before)
		self.assertEqual(stock.inventory()["wrong"], [])
		view = stock.change_view(done["name"])["lines"][0]
		self.assertEqual((view["to"], view["now"][0][1:], len(view["now"])), ([[rules.DISPLAY, 1]], [rules.WAREHOUSE, 1], len(set(ids))))
		frappe.get_doc(changes.CHANGE, done["name"]).cancel()
		self.assertEqual(here(rules.DISPLAY).get(key, 0), before[key] - 1)
		self.assertEqual(here(rules.WAREHOUSE)[ids[0]], 1)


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
