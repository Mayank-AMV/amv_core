"""The approval of customers on this site's real ERPNext (sandbox only, every record rolled back)."""

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_ai_approvals.ai_access import refusal_reason, rights_of
from amv_core.amv_ai_approvals.ai_requests import ai_user
from amv_core.amv_ai_approvals.constants import SITE_KIND_KEY
from amv_core.amv_selling.customer import CUSTOMER, FIELD, check_quotation, decide_customers
from amv_core.amv_selling.customer_rules import APPROVED, REJECTED, WAITING

NAME = "ZZ AMV Test Customer"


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
		self.assertIn("amv_core.amv_selling.customer.check_customer", events[CUSTOMER]["validate"])
		self.assertIn("amv_core.amv_selling.customer.keep_from_ai", events[CUSTOMER]["on_trash"])
		self.assertIn("amv_core.amv_selling.customer.keep_from_ai", events[CUSTOMER]["before_rename"])
		self.assertIn("amv_core.amv_selling.customer.check_quotation", events["Quotation"]["validate"])
