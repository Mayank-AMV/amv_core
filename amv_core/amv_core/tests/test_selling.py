"""AMV Core - approvals in Selling on this site's real ERPNext. The menu tests only read; the customer tests run on the sandbox only
and every record they make is rolled back."""

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_core.setup.ai_access import refusal_reason, rights_of
from amv_core.amv_core.setup.ai_requests import ai_user
from amv_core.amv_core.setup.constants import SITE_KIND_KEY
from amv_core.amv_core.setup.selling import FIELD, check_quotation, decide_customers, site_layer
from amv_core.amv_core.setup.selling_rules import APPROVED, CUSTOMER, GROUP, LISTS, REJECTED, SELLING, WAITING

NAME = "ZZ AMV Test Customer"


class TestSellingMenu(UnitTestCase):
	def test_group_stands_right_above_customer(self):
		from frappe.desk.doctype.sidebar.sidebar import resolve_sidebar

		self.assertTrue(site_layer(), "the Selling menu has no layer of this site")
		items = resolve_sidebar(SELLING, "Administrator").items
		labels = [i.get("label") for i in items]
		at = labels.index(GROUP)
		self.assertEqual(labels[at + 1:at + 5], [label for label, _dt, _icon in LISTS])
		self.assertEqual([frappe.utils.cint(i.get("child")) for i in items[at:at + 5]], [0, 1, 1, 1, 1])
		self.assertEqual((labels[at + 5], frappe.utils.cint(items[at + 5].get("child"))), (CUSTOMER, 0))

	def test_the_standard_menu_is_untouched(self):
		labels = frappe.get_all("Sidebar Item", filters={"parent": SELLING, "parenttype": "Sidebar"}, pluck="label")
		self.assertIn(CUSTOMER, labels)
		self.assertNotIn(GROUP, labels)

	def test_only_one_layer(self):
		self.assertEqual(frappe.db.count("Custom Sidebar", {"sidebar": SELLING, "user": ["in", ["", None]]}), 1)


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
		self.assertIn("amv_core.amv_core.setup.selling.check_customer", events[CUSTOMER]["validate"])
		self.assertIn("amv_core.amv_core.setup.selling.keep_from_ai", events[CUSTOMER]["on_trash"])
		self.assertIn("amv_core.amv_core.setup.selling.keep_from_ai", events[CUSTOMER]["before_rename"])
		self.assertIn("amv_core.amv_core.setup.selling.check_quotation", events["Quotation"]["validate"])
