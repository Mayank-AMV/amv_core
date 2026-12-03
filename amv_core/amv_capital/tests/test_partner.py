"""AMV Capital 0.4.0 - partner clean-up (no records are made; safe on a site holding real data).

Run: bench --site <site> run-tests --app amv_core --skip-before-tests
"""

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_capital.accounts.partner_accounts import account_doc_name, partner_account_name
from amv_core.amv_capital.services.partner_transfer import CAPITAL_TO_CURRENT, CURRENT_TO_CAPITAL, transfer_rows
from amv_core.amv_capital.validation.partner import retirement_problem


class TestRetirement(UnitTestCase):
	def test_active_without_date_ok(self):
		self.assertIsNone(retirement_problem("Active", "2026-04-01", None))

	def test_retired_needs_date(self):
		self.assertIn("needs a Date Retired", retirement_problem("Retired", "2026-04-01", None))

	def test_date_needs_retired_status(self):
		self.assertIn("must be", retirement_problem("Active", "2026-04-01", "2026-10-01"))

	def test_date_not_before_joining(self):
		self.assertIn("before Date Joined", retirement_problem("Retired", "2026-04-01", "2026-03-31"))

	def test_retired_with_date_ok(self):
		self.assertIsNone(retirement_problem("Retired", "2026-04-01", "2026-10-01"))


class TestAccountNames(UnitTestCase):
	def test_partner_account_name(self):
		self.assertEqual(partner_account_name("Asha", "Capital A/c"), "Asha - Capital A/c")

	def test_doc_name_without_number(self):
		self.assertEqual(account_doc_name("Asha - Current A/c", "AL"), "Asha - Current A/c - AL")

	def test_doc_name_with_number(self):
		self.assertEqual(account_doc_name("Asha - Capital A/c", "AL", "3101"), "3101 - Asha - Capital A/c - AL")


class TestTransferRows(UnitTestCase):
	def test_current_to_capital_credits_capital(self):
		rows = transfer_rows(CURRENT_TO_CAPITAL, "CAP", "CUR", 500)
		self.assertEqual(rows, [{"account": "CUR", "debit": 500, "credit": 0}, {"account": "CAP", "debit": 0, "credit": 500}])

	def test_capital_to_current_credits_current(self):
		rows = transfer_rows(CAPITAL_TO_CURRENT, "CAP", "CUR", 500)
		self.assertEqual(rows[0]["account"], "CAP")
		self.assertEqual(rows[1], {"account": "CUR", "debit": 0, "credit": 500})

	def test_zero_amount_refused(self):
		self.assertRaises(frappe.ValidationError, transfer_rows, CURRENT_TO_CAPITAL, "CAP", "CUR", 0)

	def test_unknown_direction_refused(self):
		self.assertRaises(frappe.ValidationError, transfer_rows, "sideways", "CAP", "CUR", 10)


class TestPartnerShape(UnitTestCase):
	def test_company_set_once(self):
		self.assertTrue(frappe.get_meta("Partner").get_field("company").set_only_once)

	def test_rename_hooks_present(self):
		from amv_core.amv_capital.doctype.partner.partner import Partner

		self.assertTrue(callable(getattr(Partner, "before_rename", None)))
		self.assertTrue(callable(getattr(Partner, "after_rename", None)))
