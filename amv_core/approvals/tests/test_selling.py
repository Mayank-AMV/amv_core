"""Approvals on this site's real ERPNext: the pages and menus (only read) and customers (sandbox only, every record rolled back)."""

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_core.setup.ai_access import refusal_reason, rights_of
from amv_core.amv_core.setup.ai_requests import ai_user
from amv_core.amv_core.setup.constants import AI_APPROVALS, SITE_KIND_KEY
from amv_core.approvals.ai_page import OLD_NAME, PICTURE
from amv_core.approvals.area_page import LAYER, site_layer, types_on_area_pages
from amv_core.approvals.areas import AREAS
from amv_core.approvals.customer import CUSTOMER, FIELD, check_quotation, decide_customers
from amv_core.approvals.customer_rules import APPROVED, REJECTED, WAITING
from amv_core.approvals.page_rules import LINE

NAME = "ZZ AMV Test Customer"


class TestAreaPages(UnitTestCase):
	def test_one_line_right_above_its_place(self):
		from frappe.desk.doctype.sidebar.sidebar import resolve_sidebar

		for area in AREAS:
			items = resolve_sidebar(area.menu, "Administrator").items
			labels = [i.get("label") for i in items]
			self.assertEqual(labels.count(LINE), 1)
			at = labels.index(LINE)
			self.assertEqual((items[at].get("link_to"), items[at + 1].get("link_to")), (area.page, area.above))
			for w in area.waiting:  # the first version's rows are gone
				self.assertNotIn(w.label, labels)

	def test_page(self):
		for area in AREAS:
			page = frappe.get_doc("Workspace", area.page)
			labels = [w.label for w in area.waiting]
			self.assertEqual((page.module, page.public, page.standard), (area.module, 1, 0))
			self.assertEqual([r.label for r in page.quick_lists], labels)
			self.assertEqual([r.number_card_name for r in page.number_cards], labels)
			for w in area.waiting:
				self.assertEqual(frappe.db.get_value("Number Card", w.label, "document_type"), w.doctype)

	def test_every_list_can_be_read(self):
		for area in AREAS:
			for row in frappe.get_doc("Workspace", area.page).quick_lists:
				filters = [f[:4] for f in frappe.parse_json(row.quick_list_filter)]
				frappe.get_list(row.document_type, filters=filters, limit_page_length=4)  # an unknown field would stop it

	def test_the_standard_menu_is_untouched_and_one_layer(self):
		for area in AREAS:
			labels = frappe.get_all("Sidebar Item", filters={"parent": area.menu, "parenttype": "Sidebar"}, pluck="label")
			self.assertNotIn(LINE, labels)
			self.assertTrue(site_layer(area))
			self.assertEqual(frappe.db.count(LAYER, {"sidebar": area.menu, "user": ["in", ["", None]]}), 1)

	def test_types_are_approved_in_one_place(self):
		self.assertEqual(types_on_area_pages(), {w.doctype for area in AREAS for w in area.waiting})


class TestAIApprovals(UnitTestCase):
	def test_the_old_name_is_gone(self):
		for doctype in ("Workspace", "Sidebar", "Desktop Icon"):
			self.assertTrue(frappe.db.exists(doctype, AI_APPROVALS), doctype)
			self.assertFalse(frappe.db.exists(doctype, OLD_NAME), doctype)

	def test_icon_opens_the_page_and_has_its_picture(self):
		icon = frappe.db.get_value("Desktop Icon", AI_APPROVALS, ["label", "link_to", "icon_image"], as_dict=True)
		self.assertEqual((icon.label, icon.link_to, icon.icon_image), (AI_APPROVALS, AI_APPROVALS, PICTURE))
		title = frappe.db.get_value("Sidebar", AI_APPROVALS, "title")
		self.assertEqual(title, AI_APPROVALS)

class TestCustomerRights(UnitTestCase):
	def test_customer_may_be_asked_for_but_only_to_make_new_ones(self):
		self.assertIsNone(refusal_reason(CUSTOMER))
		self.assertIn("create", rights_of(CUSTOMER))
		for right in ("write", "amend", "submit", "cancel", "delete"):
			self.assertNotIn(right, rights_of(CUSTOMER))

	def test_field(self):
		df = frappe.get_meta(CUSTOMER).get_field(FIELD)
		self.assertTrue(df and df.read_only and df.no_copy)
		self.assertFalse(frappe.db.count(CUSTOMER, {FIELD: ["is", "not set"]}))


class TestCustomerApproval(UnitTestCase):
	def setUp(self):
		if frappe.conf.get(SITE_KIND_KEY) != "sandbox":
			self.skipTest("only on the sandbox")
		if not frappe.db.exists("User", ai_user()):
			self.skipTest("no AI user on this site")
		self.assertFalse(frappe.db.exists(CUSTOMER, {"customer_name": NAME}), "a test customer was left behind")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def make(self, user, **values):
		frappe.set_user(user)
		try:
			doc = frappe.get_doc({"doctype": CUSTOMER, "customer_name": NAME, "customer_type": "Individual", **values})
			doc.insert(ignore_permissions=True)  # the lock must hold even for someone with every right
			return doc.name
		finally:
			frappe.set_user("Administrator")

	def state(self, name):
		row = frappe.db.get_value(CUSTOMER, name, [FIELD, "disabled"], as_dict=True)
		return row[FIELD], row.disabled

	def test_made_by_the_ai_waits_whatever_it_sends(self):
		name = self.make(ai_user(), **{FIELD: APPROVED, "disabled": 0})
		self.assertEqual(self.state(name), (WAITING, 1))

	def test_with_a_mobile_number(self):
		name = self.make(ai_user(), mobile_no="9000000000")
		self.assertEqual(self.state(name), (WAITING, 1))

	def test_made_by_the_owner_is_approved(self):
		self.assertEqual(self.state(self.make("Administrator")), (APPROVED, 0))

	def test_ai_cannot_decide(self):
		name = self.make(ai_user())
		frappe.set_user(ai_user())
		self.assertRaises(frappe.PermissionError, decide_customers, [name])
		frappe.set_user("Administrator")
		self.assertEqual(self.state(name), (WAITING, 1))

	def test_a_save_does_not_switch_it_on(self):
		name = self.make(ai_user())
		doc = frappe.get_doc(CUSTOMER, name)
		doc.update({"disabled": 0, FIELD: APPROVED})
		doc.save()
		self.assertEqual(self.state(name), (WAITING, 1))

	def test_approve_then_the_ai_is_locked_out(self):
		name = self.make(ai_user())
		self.assertEqual(decide_customers([name]), [name])
		self.assertEqual(self.state(name), (APPROVED, 0))
		self.assertEqual(decide_customers([name]), [])  # already decided
		frappe.set_user(ai_user())
		doc = frappe.get_doc(CUSTOMER, name)
		doc.customer_name = NAME + " 2"
		self.assertRaises(frappe.ValidationError, doc.save, ignore_permissions=True)
		self.assertRaises(frappe.ValidationError, frappe.delete_doc, CUSTOMER, name, ignore_permissions=True)

	def test_reject_and_approve_after_all(self):
		name = self.make(ai_user())
		decide_customers([name], approve=0)
		self.assertEqual(self.state(name), (REJECTED, 1))
		decide_customers([name])
		self.assertEqual(self.state(name), (APPROVED, 0))

	def test_waiting_customer_cannot_be_used(self):
		from erpnext.accounts.party import validate_party_frozen_disabled

		name = self.make(ai_user())
		quotation = frappe.get_doc({"doctype": "Quotation", "quotation_to": CUSTOMER, "party_name": name})
		self.assertRaises(frappe.ValidationError, check_quotation, quotation)
		company = frappe.db.get_value("Company", {}, "name")
		self.assertRaises(frappe.ValidationError, validate_party_frozen_disabled, company, CUSTOMER, name)  # order and invoice
		decide_customers([name])
		check_quotation(quotation)
		validate_party_frozen_disabled(company, CUSTOMER, name)

	def test_the_rules_are_switched_on(self):
		events = frappe.get_hooks("doc_events")
		self.assertIn("amv_core.approvals.customer.check_customer", events[CUSTOMER]["validate"])
		self.assertIn("amv_core.approvals.customer.keep_from_ai", events[CUSTOMER]["on_trash"])
		self.assertIn("amv_core.approvals.customer.keep_from_ai", events[CUSTOMER]["before_rename"])
		self.assertIn("amv_core.approvals.customer.check_quotation", events["Quotation"]["validate"])
