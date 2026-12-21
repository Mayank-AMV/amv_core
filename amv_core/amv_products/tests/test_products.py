"""AMV Products - the Products page's functions against this site's real ERPNext. Sandbox only; every test is rolled back."""

from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_core.setup.ai_requests import ai_user
from amv_core.amv_core.setup.approvals import PRODUCTS_CARD, PRODUCTS_PAGE
from amv_core.amv_core.setup.constants import APPROVALS, NEVER_TYPES, SITE_KIND_KEY
from amv_core.amv_products import feed, notes, products
from amv_core.amv_products.tests.test_feed import ID, line

READY = {"item_code": "ZZ-AMVTEST-CODE", "lantav_supply_status": "Orderable", "lantav_hsn_status": "Provisional"}
ITEM = READY["item_code"]


class TestPageParts(UnitTestCase):
	def test_page_menu_icon_card(self):
		self.assertTrue(frappe.db.exists("Page", PRODUCTS_PAGE))
		roles = frappe.get_all("Has Role", filters={"parent": PRODUCTS_PAGE, "parenttype": "Page"}, pluck="role")
		self.assertEqual(roles, ["System Manager"])
		first = frappe.get_all("Sidebar Item", filters={"parent": "AMV Products", "parenttype": "Sidebar"}, fields=["link_type", "link_to"],
		                       order_by="idx", limit_page_length=1)[0]
		self.assertEqual((first.link_type, first.link_to), ("Page", PRODUCTS_PAGE))
		labels = frappe.get_all("Sidebar Item", filters={"parent": "AMV Products", "parenttype": "Sidebar"}, pluck="label", order_by="idx")
		self.assertEqual(labels, ["Approvals", "Products", "HSN", "Selling prices", "History"])
		# a web address in the menu opens a new tab: every line links to a page or a record type (21 Dec 2026)
		self.assertFalse(frappe.db.exists("Sidebar Item", {"parent": "AMV Products", "parenttype": "Sidebar", "link_type": "URL"}))
		routes = frappe.get_all("Sidebar Item", filters={"parent": "AMV Products", "link_to": PRODUCTS_PAGE}, pluck="route", order_by="idx")
		self.assertEqual([r or "" for r in routes], ["", "products", "hsn", "prices"])
		self.assertTrue(frappe.db.exists("Number Card", PRODUCTS_CARD))
		self.assertIn("Products to approve", frappe.get_all("Sidebar Item", filters={"parent": APPROVALS, "parenttype": "Sidebar"}, pluck="label"))

	def test_icon_if_the_site_shows_icons(self):
		from frappe.desk.doctype.desktop_settings.desktop_settings import is_desktop_icons_page

		if not is_desktop_icons_page():
			self.skipTest("this site does not use the icon page")
		self.assertTrue(frappe.db.exists("Desktop Icon", "AMV Products"))

	def test_history_is_written_by_the_app_only(self):
		for doctype in (notes.LOG, notes.RUN):
			self.assertIn(doctype, NEVER_TYPES)
			for p in frappe.get_all("DocPerm", filters={"parent": doctype}, fields=["role", "write", "create", "delete"]):
				self.assertFalse(p.write or p.create or p.delete, f"{doctype}: {p.role}")


class TestProducts(UnitTestCase):
	def setUp(self):
		if frappe.conf.get(SITE_KIND_KEY) != "sandbox":
			self.skipTest("only on the sandbox")
		self.assertFalse(frappe.db.exists("Item", {"lantav_id": ID}), "a test item was left behind")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.clear_cache(doctype="Item")

	def value(self, field, item=ITEM):
		return frappe.db.get_value("Item", item, field)

	def kinds(self):
		return frappe.get_all(notes.LOG, filters={"lantav_id": ID}, pluck="kind")

	def test_clean_product_is_approved(self):
		feed.take(line(**READY))
		self.assertEqual((self.value("disabled"), self.value("lantav_approval")), (1, "Waiting"))
		page = products.overview("ZZ AMV test group")
		self.assertEqual([r.name for r in page["clean"]], [ITEM])
		self.assertEqual((page["clean"][0].basic, page["clean"][0].mrp), (100, 118))
		self.assertEqual(products.approve([ITEM]), {"approved": [ITEM], "refused": []})
		self.assertEqual((self.value("disabled"), self.value("lantav_approval")), (0, "Approved"))
		self.assertEqual(self.kinds(), ["Approved"])
		self.assertEqual(products.approve([ITEM])["approved"], [])
		feed.take(line(**READY, item_name="ZZ AMV other name"))
		self.assertEqual((self.value("disabled"), self.value("lantav_approval")), (0, "Approved"))

	def test_doubtful_product_needs_a_look(self):
		feed.take(line())
		r = products.approve([ID])
		self.assertEqual((r["approved"], r["refused"][0]["item"]), ([], ID))
		self.assertEqual(self.value("disabled", ID), 1)
		self.assertEqual(products.approve([ID], looked=1)["approved"], [ID])

	def test_switch_off_and_wait_again(self):
		feed.take(line(**READY))
		products.approve([ITEM])
		products.switch_off(ITEM, "not sold any more")
		self.assertEqual((self.value("disabled"), self.value("lantav_approval")), (1, "Switched off"))
		self.assertEqual(products.approve([ITEM])["approved"], [])
		products.wait_again(ITEM, "sold again")
		self.assertEqual((self.value("disabled"), self.value("lantav_approval")), (1, "Waiting"))

	def test_hsn_with_the_bill(self):
		feed.take(line(**READY))
		self.assertRaises(frappe.ValidationError, products.confirm_hsn, ITEM, "99999999", "bill 1")
		self.assertRaises(frappe.ValidationError, products.confirm_hsn, ITEM, "94016100", "")
		self.assertEqual(products.confirm_hsn(ITEM, "94017100", "bill 1")["result"], "different")
		self.assertEqual((self.value("gst_hsn_code"), self.value("lantav_hsn_status")), ("94016100", "Provisional"))
		self.assertEqual(products.confirm_hsn(ITEM, "94017100", "bill 1", replace=1)["result"], "replaced")
		self.assertEqual((self.value("gst_hsn_code"), self.value("lantav_hsn_status")), ("94017100", "Confirmed"))
		feed.take(line(**READY))
		self.assertEqual(self.value("gst_hsn_code"), "94017100")

	def test_price_by_hand(self):
		feed.take(line(**READY))
		self.assertRaises(frappe.ValidationError, products.add_price, ITEM, "basic", 110, "2026-11-01", "new list")
		self.assertRaises(frappe.ValidationError, products.add_price, ITEM, "basic", 0, "2026-12-01", "new list")
		products.add_price(ITEM, "basic", 110, "2026-12-01", "new list")
		rates = frappe.get_all("Item Price", filters={"item_code": ITEM, "price_list": "Standard Selling"}, pluck="price_list_rate")
		self.assertEqual(sorted(rates), [100, 110])

	def test_line_on_the_erpnext_bar(self):
		from frappe.desk.doctype.dock.dock import drop_dock_caches, get_app_base, get_dock, mounted_apps, resolve_app_dock

		from amv_core.patches.v0_6_0 import products_on_bar

		self.assertEqual(mounted_apps().get("amv_core"), "erpnext")
		self.assertFalse(products_on_bar.missing(get_app_base("erpnext")))
		# an arranged bar keeps its own lines and order; the new line comes once, at the end
		# after the roll-back the site must also forget the trial bar it remembered
		self.addCleanup(lambda: (frappe.clear_cache(), drop_dock_caches("")))
		mine = get_dock("erpnext", user=frappe.session.user)
		mine = frappe.get_doc("Dock", mine.name) if mine else frappe.new_doc("Dock", app="erpnext", user=frappe.session.user)
		mine.set("items", [{"link_type": "Sidebar", "link_to": "Stock"}, {"link_type": "Sidebar", "link_to": "Accounts"}])
		mine.save(ignore_permissions=True)
		products_on_bar.execute()
		products_on_bar.execute()
		rail = [r["link_to"] for r in resolve_app_dock("erpnext")]
		self.assertEqual([r for r in rail if r in ("Stock", "Accounts", "AMV Products")], ["Stock", "Accounts", "AMV Products"])

	def test_products_tree(self):
		feed.take(line(**READY))
		brand = next(e for e in products.browse_view()["entries"] if e["name"] == "ZZ AMV test brand")
		self.assertEqual((brand["lines"], brand["waiting"]), (1, 1))
		path = ["ZZ AMV test brand", "ZZ division", "ZZ category", "ZZ AMV test group"]
		product = products.browse_view(frappe.as_json(path))["entries"][0]
		row = product["rows"][0]
		self.assertEqual((product["name"], product["kind"]), ("ZZ AMV bench", "Fixed"))
		self.assertEqual((row.lantav_variant, row.lantav_colour, row.item_code, row.basic, row.state), ("small bench", "Red", ITEM, 100, "Waiting"))

	def test_hsn_view(self):
		feed.take(line(**READY))
		view = products.hsn_view("94016100", "Provisional")
		self.assertIn(ITEM, [r.name for r in view["items"]])
		code = next(c for c in view["codes"] if c["hsn"] == "94016100")
		self.assertIn("ZZ AMV test group", code["types"])
		self.assertEqual(code["items"], code["Estimated"] + code["Provisional"] + code["Confirmed"])
		self.assertNotIn(ITEM, [r.name for r in products.hsn_view("94016100", "Confirmed")["items"]])

	def test_prices_view(self):
		feed.take(line(**READY))
		products.add_price(ITEM, "basic", 110, "2099-01-01", "next list")
		row = products.prices_view("ZZ AMV test group")["items"][0]
		self.assertEqual((row.name, row.basic["rate"], row.basic["next"], row.mrp["rate"]), (ITEM, 100, 110, 118))

	def test_correction_is_written_and_closed(self):
		feed.take(line(**READY))
		name = products.suggest_correction(ITEM, "colour should be brown")["note"]
		self.assertEqual(frappe.db.get_value(notes.LOG, name, "status"), "Open")
		self.assertEqual(self.value("item_name"), "ZZ AMV test bench")
		products.close_note(name, "corrected in the folder")
		self.assertEqual(frappe.db.get_value(notes.LOG, name, "status"), "Done")
		self.assertRaises(frappe.ValidationError, products.close_note, name, "again")
		doc = frappe.get_doc(notes.LOG, name)
		doc.detail = "changed"
		self.assertRaises(frappe.ValidationError, doc.save)
		self.assertRaises(frappe.ValidationError, doc.delete)

	def test_run_flags_and_refusals(self):
		with patch.object(feed, "_keep"):
			run = feed.start_run(3)
			# a refused line is rolled back: here that would undo the run too, so the run is made firm only in real life
			with patch.object(frappe.db, "rollback"):
				self.assertRaises(frappe.ValidationError, feed.receive_item, line(gst_hsn_code="1"), run)
			feed.receive_item(line(**READY), run)
			products.confirm_hsn(ITEM, "94017100", "bill 1", replace=1)
			feed.receive_item(line(**READY), run)
			feed.receive_item(line(**READY), run)
			feed.finish_run(run)
		r = frappe.get_doc(notes.RUN, run)
		self.assertEqual((r.made, r.changed, r.unchanged, r.refused, r.flagged), (1, 0, 2, 1, 2))
		self.assertEqual(frappe.db.count(notes.LOG, {"lantav_id": ID, "kind": notes.FLAG}), 1)
		self.assertEqual(frappe.db.count(notes.LOG, {"lantav_id": ID, "kind": notes.REFUSED, "status": "Open"}), 0)
		self.assertRaises(frappe.ValidationError, feed.receive_item, line(**READY), run)

	def test_search_shows_switched_off_items(self):
		feed.take(line(**READY))
		self.assertIn(ITEM, [r[0] for r in products.search_items("Item", "ZZ-AMVTEST", "name", 0, 10, {})])

	def test_only_the_owner(self):
		feed.take(line(**READY))
		for user in ("Guest", ai_user()):
			if not frappe.db.exists("User", user):
				continue
			frappe.set_user(user)
			self.assertRaises(frappe.PermissionError, products.overview)
			self.assertRaises(frappe.PermissionError, products.approve, [ITEM])
			self.assertRaises(frappe.PermissionError, products.confirm_hsn, ITEM, "94016100", "bill 1")
		frappe.set_user("Administrator")
		self.assertEqual(self.value("disabled"), 1)
