"""AMV Products - the Products page's functions against this site's real ERPNext. Sandbox only; every test is rolled back."""

from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_ai_approvals.ai_requests import ai_user
from amv_core.amv_products.approvals import PRODUCTS_CARD, PRODUCTS_PAGE
from amv_core.amv_ai_approvals.constants import AI_APPROVALS, NEVER_TYPES, SITE_KIND_KEY
from amv_core.amv_products import feed, notes, order_stop, products
from amv_core.amv_products.store import PRODUCT
from amv_core.amv_products.tests.test_feed import CODE, ID, ProductTest, facts, line


class TestPageParts(UnitTestCase):
	def test_page_menu_icon_card(self):
		self.assertTrue(frappe.db.exists("Page", PRODUCTS_PAGE))
		roles = frappe.get_all("Has Role", filters={"parent": PRODUCTS_PAGE, "parenttype": "Page"}, pluck="role")
		self.assertEqual(roles, ["System Manager"])
		first = frappe.get_all("Sidebar Item", filters={"parent": "AMV Products", "parenttype": "Sidebar"}, fields=["link_type", "link_to"],
		                       order_by="idx", limit_page_length=1)[0]
		self.assertEqual((first.link_type, first.link_to), ("Page", PRODUCTS_PAGE))
		labels = frappe.get_all("Sidebar Item", filters={"parent": "AMV Products", "parenttype": "Sidebar"}, pluck="label", order_by="idx")
		self.assertEqual(labels, ["Approvals", "Products", "Price list", "HSN codes", "Product configuration", "Source data", "To be confirmed", "History"])
		# a web address in the menu opens a new tab: every line links to a page or a record type (21 Dec 2026)
		self.assertFalse(frappe.db.exists("Sidebar Item", {"parent": "AMV Products", "parenttype": "Sidebar", "link_type": "URL"}))
		routes = frappe.get_all("Sidebar Item", filters={"parent": "AMV Products", "link_to": PRODUCTS_PAGE}, pluck="route", order_by="idx")
		self.assertEqual([r or "" for r in routes], ["", "products", "prices", "hsn", "configuration", "sources", "missing"])
		self.assertTrue(frappe.db.exists("Number Card", PRODUCTS_CARD))
		self.assertIn("Products to approve", frappe.get_all("Sidebar Item", filters={"parent": AI_APPROVALS, "parenttype": "Sidebar"}, pluck="label"))

	def test_icon_if_the_site_shows_icons(self):
		from frappe.desk.doctype.desktop_settings.desktop_settings import is_desktop_icons_page

		if not is_desktop_icons_page():
			self.skipTest("this site does not use the icon page")
		self.assertTrue(frappe.db.exists("Desktop Icon", "AMV Products"))

	def test_records_are_written_by_the_app_only(self):
		for doctype in (PRODUCT, notes.LOG, notes.RUN):
			self.assertIn(doctype, NEVER_TYPES)
			for p in frappe.get_all("DocPerm", filters={"parent": doctype}, fields=["role", "write", "create", "delete"]):
				self.assertFalse(p.write or p.create or p.delete, f"{doctype}: {p.role}")


class TestGstRates(UnitTestCase):
	"""The GST column reads the tax rules on ERPNext's own HSN records."""

	def tearDown(self):
		frappe.db.rollback()

	def test_rate_from_the_hsn_record(self):
		if frappe.conf.get(SITE_KIND_KEY) != "sandbox":
			self.skipTest("only on the sandbox")
		if not frappe.get_meta("Item Tax Template").has_field("gst_rate"):
			self.skipTest("no India Compliance rates on this site")
		template = frappe.get_all("Item Tax Template", filters={"gst_rate": 18, "disabled": 0}, pluck="name", limit=1)
		hsn = frappe.get_all("GST HSN Code", pluck="name", limit=1)
		if not template or not hsn:
			self.skipTest("no 18 % template or no HSN record")
		doc = frappe.get_doc("GST HSN Code", hsn[0])
		doc.set("taxes", [{"item_tax_template": template[0]}])
		doc.save(ignore_permissions=True)
		self.assertEqual(products._gst_rates([hsn[0], ""]), {hsn[0]: [18.0]})
		doc.set("taxes", [])
		doc.save(ignore_permissions=True)
		self.assertEqual(products._gst_rates([hsn[0]]), {hsn[0]: []})


class TestProducts(ProductTest):
	def ready(self, **changes):
		feed.take(line())
		feed.take_facts(facts(**changes))

	def kinds(self):
		return frappe.get_all(notes.LOG, filters={"lantav_id": ID}, pluck="kind")

	def test_clean_product_becomes_an_item(self):
		self.ready()
		page = products.overview("ZZ AMV test group")
		self.assertEqual([(r.name, r.basic, r.mrp) for r in page["lists"]["clean"]["rows"]], [(ID, 100, 118)])
		self.assertFalse(frappe.db.exists("Item", CODE))
		self.assertEqual(products.approve([ID]), {"approved": [ID], "refused": []})
		item = frappe.get_doc("Item", CODE)
		self.assertEqual((item.disabled, item.lantav_approval, item.lantav_id, item.gst_hsn_code, item.stock_uom, item.item_group, item.brand),
		                 (0, "Approved", ID, "94016100", "Nos", "ZZ AMV test group", "ZZ AMV test brand"))
		self.assertEqual(frappe.db.count("Item Price", {"item_code": CODE}), 2)
		self.assertEqual(self.product("item", "lantav_approval", "to_decide"), (CODE, "Approved", 0))
		self.assertEqual(self.kinds(), ["Approved"])
		self.assertEqual(products.approve([ID])["approved"], [])

	def test_gst_column(self):
		self.ready()
		row = products.overview("ZZ AMV test group")["lists"]["clean"]["rows"][0]
		self.assertEqual((row.gst["rate"], row.gst["implied"], row.gst["fits"]), ("18 %", 18.0, True))
		with patch.object(products, "_gst_rates", lambda codes: {c: [] for c in codes}):
			self.assertEqual(products.overview("ZZ AMV test group")["lists"]["error"]["rows"][0].reasons, ["No GST rate on the HSN"])
			self.assertEqual(products.approve([ID])["refused"], [{"item": ID, "why": "No GST rate on the HSN"}])
			self.assertEqual(products.approve([ID], "confirm")["approved"], [])

	def test_mrp_that_does_not_fit_the_gst(self):
		self.ready(prices=[{"kind": "basic", "rate": 100, "valid_from": "2026-11-04"}, {"kind": "mrp", "rate": 112, "valid_from": "2026-11-04"}])
		self.assertEqual(products.approve([ID])["refused"], [{"item": ID, "why": "MRP does not fit GST 18 %"}])

	def test_without_hsn_never(self):
		feed.take(line())
		page = products.overview("ZZ AMV test group")
		self.assertIn("HSN missing", page["lists"]["error"]["rows"][0].reasons)
		self.assertGreaterEqual(page["counts"]["error"], 1)
		self.assertEqual(products.approve([ID], "confirm")["approved"], [])
		self.assertRaises(frappe.ValidationError, products.approve, [ID], "error")
		self.assertFalse(frappe.db.exists("Item", CODE))

	def test_not_known_yet_is_approved_as_its_own_group(self):
		self.ready(lantav_hsn_status="Estimated")
		self.assertEqual(products.approve([ID])["refused"], [{"item": ID, "why": "HSN estimated"}])
		self.assertEqual(products.names_to_approve("confirm", "ZZ AMV test group")["names"], [ID])
		self.assertRaises(frappe.ValidationError, products.names_to_approve, "error")
		self.assertEqual(products.approve([ID], "confirm")["approved"], [ID])

	def test_without_code_and_price_it_enters_with_our_own_number(self):
		feed.take(line(item_code=ID))
		feed.take_facts(facts(lantav_supply_status="Ask Interio", lantav_price_status="On request", prices=[]))
		self.assertEqual(products.approve([ID], "confirm")["approved"], [ID])
		self.assertEqual((self.value("lantav_supply_status", ID), self.value("disabled", ID), frappe.db.count("Item Price", {"item_code": ID})), ("Ask Interio", 0, 0))
		view = products.missing_view("ZZ AMV test group")
		self.assertEqual([(x["row"].name, x["row"].state, x["missing"]) for x in view["items"]], [(ID, "On", ["Code", "Price", "Picture"])])
		self.assertEqual((view["counts"]["Price"], products.missing_view("ZZ AMV test group", "Size")["items"]), (1, []))
		products.missing_sheet("ZZ AMV test group")
		self.assertEqual((frappe.response["type"], frappe.response["filecontent"][:2]), ("binary", b"PK"))

	def test_order_and_invoice_wait_for_the_code_and_price(self):
		feed.take(line(item_code=ID))
		feed.take_facts(facts(lantav_supply_status="Ask Interio", lantav_price_status="On request", prices=[]))
		products.approve([ID], "confirm")
		for doctype, price in (("Sales Order", True), ("Sales Invoice", True), ("Purchase Order", False)):
			self.assertIn("amv_core.amv_products.order_stop.check", frappe.get_hooks("doc_events")[doctype]["validate"])
			doc = frappe.new_doc(doctype)
			doc.append("items", {"item_code": ID, "item_name": "ZZ bench", "qty": 1, "rate": 0})
			with self.assertRaises(frappe.ValidationError) as stop:
				order_stop.check(doc)
			self.assertIn("ZZ bench: the code is to be confirmed", str(stop.exception))
			self.assertEqual("the price is to be confirmed" in str(stop.exception), price)
		feed.take(line())
		feed.take_facts(facts())  # code and price have come
		doc = frappe.new_doc("Sales Order")
		doc.append("items", {"item_code": CODE, "qty": 1, "rate": 100})
		order_stop.check(doc)

	def test_no_second_item_with_the_same_code(self):
		self.ready()
		frappe.db.set_value(PRODUCT, ID, "item_code", frappe.get_all("Item", filters={"lantav_id": ("is", "not set")}, pluck="name", limit=1)[0])
		r = products.approve([ID])
		self.assertEqual((r["approved"], self.product("item", "lantav_approval")), ([], (None, "Waiting")))

	def test_switch_off_and_wait_again(self):
		self.approved()
		products.switch_off(ID, "not sold any more")
		self.assertEqual((self.value("disabled"), self.value("lantav_approval")), (1, "Switched off"))
		self.assertEqual(products.approve([ID])["approved"], [])
		products.wait_again(ID, "sold again")
		self.assertEqual((self.value("disabled"), self.product("lantav_approval", "to_decide")), (1, ("Waiting", 1)))
		self.assertEqual(products.approve([ID])["approved"], [ID])
		self.assertEqual((self.value("disabled"), frappe.db.count("Item Price", {"item_code": CODE})), (0, 2))

	def test_switch_off_before_it_is_an_item(self):
		self.ready()
		products.switch_off(ID, "we do not sell it")
		self.assertEqual(self.product("lantav_approval", "to_decide"), ("Switched off", 0))
		self.assertFalse(frappe.db.exists("Item", CODE))

	def test_hsn_by_hand(self):
		feed.take(line())
		self.assertRaises(frappe.ValidationError, products.set_hsn, "99999999", "price list", ID)
		self.assertRaises(frappe.ValidationError, products.set_hsn, "94016100", "price list")
		self.assertIn({"item_group": "ZZ AMV test group", "items": 1}, products.hsn_view("none")["missing"])
		self.assertEqual(products.set_hsn("94017100", "like the others", item_group="ZZ AMV test group"), {"result": "set", "items": 1})
		self.assertEqual(self.product("gst_hsn_code", "lantav_hsn_status"), ("94017100", "Set by hand"))
		self.assertRaises(frappe.ValidationError, products.set_hsn, "94016100", "again", None, "ZZ AMV test group")
		self.assertEqual(len(feed.take_facts(facts())["flags"]), 1)
		self.assertEqual(products.approve([ID])["approved"], [ID])
		products.set_hsn("94016100", "better", ID)
		self.assertEqual((self.value("gst_hsn_code"), self.value("lantav_hsn_status")), ("94016100", "Set by hand"))

	def test_hsn_with_the_bill(self):
		self.approved()
		self.assertRaises(frappe.ValidationError, products.confirm_hsn, ID, "99999999", "bill 1")
		self.assertRaises(frappe.ValidationError, products.confirm_hsn, ID, "94016100", "")
		self.assertEqual(products.confirm_hsn(ID, "94017100", "bill 1")["result"], "different")
		self.assertEqual((self.value("gst_hsn_code"), self.value("lantav_hsn_status")), ("94016100", "Provisional"))
		self.assertEqual(products.confirm_hsn(ID, "94017100", "bill 1", replace=1)["result"], "replaced")
		self.assertEqual((self.value("gst_hsn_code"), self.value("lantav_hsn_status")), ("94017100", "Confirmed"))
		feed.take_facts(facts())
		self.assertEqual((self.value("gst_hsn_code"), self.product("to_decide")), ("94017100", 0))
		self.assertRaises(frappe.ValidationError, products.set_hsn, "94016100", "by hand", ID)

	def test_bill_for_a_product_without_hsn(self):
		feed.take(line())
		self.assertEqual(products.confirm_hsn(ID, "94016100", "bill 1")["result"], "confirmed")
		self.assertEqual(self.product("gst_hsn_code", "lantav_hsn_status"), ("94016100", "Confirmed"))

	def test_price_by_hand(self):
		self.approved()
		self.assertRaises(frappe.ValidationError, products.add_price, ID, "basic", 110, "2026-11-01", "new list")
		self.assertRaises(frappe.ValidationError, products.add_price, ID, "basic", 0, "2026-12-01", "new list")
		products.add_price(ID, "basic", 110, "2026-12-01", "new list")
		self.assertEqual((self.rates(), self.product("to_decide")), ([100, 110], 0))

	def test_price_by_hand_before_the_item(self):
		feed.take(line())
		products.add_price(ID, "basic", 110, "2026-12-01", "asked the shop")
		self.assertEqual(self.product("basic_rate", "lantav_price_status"), (110, "Provisional"))
		self.assertEqual(products.prices_view("ZZ AMV test group")["items"][0].basic["rate"], 110)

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
		self.ready()
		brand = next(e for e in products.browse_view()["entries"] if e["name"] == "ZZ AMV test brand")
		self.assertEqual((brand["lines"], brand["waiting"]), (1, 1))
		path = frappe.as_json(["ZZ AMV test brand", "ZZ division", "ZZ category", "ZZ AMV test group"])
		product = products.browse_view(path)["entries"][0]
		row = product["rows"][0]
		self.assertEqual((product["name"], product["kind"]), ("ZZ AMV bench", "Fixed"))
		self.assertEqual((row.lantav_variant, row.lantav_colour, row.item_code, row.basic, row.state), ("small bench", "Red", CODE, 100, "Waiting"))
		products.approve([ID])
		self.assertEqual(products.browse_view(path)["entries"][0]["rows"][0].state, "On")

	def test_hsn_view(self):
		self.ready()
		with patch.object(products, "SHOW", None):  # the page shows the first 200 only, and a full site has more
			view = products.hsn_view("94016100", "Provisional")
		self.assertIn(ID, [r.name for r in view["items"]])
		code = next(c for c in view["codes"] if c["hsn"] == "94016100")
		self.assertIn("ZZ AMV test group", code["types"])
		self.assertEqual(code["items"], sum(code[s] for s in ("Estimated", "Provisional", "Confirmed", "Set by hand")))
		self.assertNotIn(ID, [r.name for r in products.hsn_view("94016100", "Confirmed")["items"]])

	def test_prices_view(self):
		self.approved()
		products.add_price(ID, "basic", 110, "2099-01-01", "next list")
		row = products.prices_view("ZZ AMV test group")["items"][0]
		self.assertEqual((row.name, row.basic["rate"], row.basic["next"], row.mrp["rate"]), (ID, 100, 110, 118))

	def test_all_clean_together(self):
		self.ready()
		every, one = products.names_to_approve("clean"), products.names_to_approve("clean", "ZZ AMV test group")
		self.assertIn(ID, every["names"])
		self.assertEqual((one["names"], one["types"]), ([ID], [{"item_group": "ZZ AMV test group", "items": 1}]))
		self.assertEqual(sum(t["items"] for t in every["types"]), len(every["names"]))
		self.assertEqual(products.approve(one["names"])["approved"], [ID])
		self.assertNotIn(ID, products.names_to_approve("clean")["names"])

	def test_doubtful_ones_are_not_among_all_clean(self):
		self.ready(lantav_hsn_status="Estimated")
		self.assertNotIn(ID, products.names_to_approve("clean")["names"])

	def test_configuration_view(self):
		self.approved()
		feed.take_fits({"lantav_id": ID, "lantav_size": "10 x 20 x 30", "lantav_needs": "ZZ-NOT-THERE"})
		view = products.configuration_view("ZZ AMV test group")
		self.assertEqual([(x["row"].name, x["kind"], x["reasons"]) for x in view["items"]], [(ID, "Products with parts", ["No part to choose is approved"])])
		self.assertEqual((view["look"], view["names"], products.configuration_view("ZZ AMV test group", status="Ready")["items"]), (1, {}, []))

	def test_sources_view(self):
		self.ready()
		first = products.sources_view("ZZ AMV test group")
		self.assertEqual((first["none"], [x["not_in"] for x in first["items"]]), (1, [["No source data"]]))
		feed.take_sources({"lantav_id": ID, "list_words": "ZZ BENCH", "list_name": "ZZ list"})
		view = products.sources_view("ZZ AMV test group", "Not in catalogue")
		self.assertEqual([(x["row"].name, x["row"].list_words, x["not_in"]) for x in view["items"]], [(ID, "ZZ BENCH", ["Not in catalogue", "No brief"])])
		self.assertEqual((view["counts"], view["none"], products.sources_view("ZZ AMV test group", "Not in price list")["items"]), ({"list": 1, "catalogue": 0, "brief": 0}, 0, []))

	def test_correction_is_written_and_closed(self):
		self.ready()
		name = products.suggest_correction(ID, "colour should be brown")["note"]
		self.assertEqual(frappe.db.get_value(notes.LOG, name, "status"), "Open")
		self.assertEqual(self.product("lantav_colour"), "Red")
		self.assertTrue(next(n for n in products.overview()["open"] if n.name == name).known)
		products.close_note(name, "corrected in the folder")
		self.assertEqual(frappe.db.get_value(notes.LOG, name, "status"), "Done")
		self.assertRaises(frappe.ValidationError, products.close_note, name, "again")
		doc = frappe.get_doc(notes.LOG, name)
		doc.detail = "changed"
		self.assertRaises(frappe.ValidationError, doc.save)
		self.assertRaises(frappe.ValidationError, doc.delete)
		self.assertRaises(frappe.ValidationError, frappe.get_doc(PRODUCT, ID).delete)

	def test_run_and_refusals(self):
		with patch.object(feed, "_keep"):
			run = feed.start_run(3)
			# a refused line is rolled back: here that would undo the run too, so the run is made firm only in real life
			with patch.object(frappe.db, "rollback"):
				self.assertRaises(frappe.ValidationError, feed.receive_item, line(brand=""), run)
			feed.receive_item(line(), run)
			feed.receive_item(line(), run)
			feed.receive_item(line(lantav_colour="Blue"), run)
			feed.finish_run(run)
		r = frappe.get_doc(notes.RUN, run)
		self.assertEqual((r.made, r.changed, r.unchanged, r.refused, r.flagged), (1, 1, 1, 1, 0))
		self.assertEqual(frappe.db.count(notes.LOG, {"lantav_id": ID, "kind": notes.REFUSED, "status": "Open"}), 0)
		self.assertRaises(frappe.ValidationError, feed.receive_item, line(), run)

	def test_the_two_halves_close_only_their_own_refusal(self):
		feed.take(line())
		feed.receive_facts([facts(gst_hsn_code="99999999")])
		open_lines = {"lantav_id": ID, "kind": notes.REFUSED, "status": "Open"}
		feed.receive_item(line())
		self.assertEqual(frappe.db.count(notes.LOG, open_lines), 1)
		feed.receive_facts([facts()])
		self.assertEqual(frappe.db.count(notes.LOG, open_lines), 0)

	def test_search_finds_waiting_products(self):
		feed.take(line())
		for words in ("ZZ-AMVTEST", "ZZ AMV test bench"):
			self.assertIn(ID, [r[0] for r in products.search_items(PRODUCT, words, "name", 0, 10, {})])

	def test_only_the_owner(self):
		self.ready()
		for user in ("Guest", ai_user()):
			if not frappe.db.exists("User", user):
				continue
			frappe.set_user(user)
			self.assertRaises(frappe.PermissionError, products.overview)
			self.assertRaises(frappe.PermissionError, products.approve, [ID])
			self.assertRaises(frappe.PermissionError, products.names_to_approve, "clean")
			self.assertRaises(frappe.PermissionError, products.missing_view)
			self.assertRaises(frappe.PermissionError, products.missing_sheet)
			self.assertRaises(frappe.PermissionError, products.set_hsn, "94016100", "by hand", ID)
			self.assertRaises(frappe.PermissionError, products.confirm_hsn, ID, "94016100", "bill 1")
		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists("Item", CODE))
