"""AMV Selling - the rules without a database (they also run on a PC)."""

import unittest

from amv_core.amv_selling.approvals import SELLING
from amv_core.amv_selling.customer_rules import APPROVED, REJECTED, WAITING, customer_state, quotation_refusal


class TestApprovals(unittest.TestCase):
	def test_what_waits_in_selling(self):
		self.assertEqual([w.doctype for w in SELLING.waiting], ["Customer", "Quotation", "Sales Order", "Sales Invoice"])
		self.assertEqual(SELLING.waiting[0].mark, ("lantav_approval", WAITING))


class TestCustomerRules(unittest.TestCase):
	def test_new_customer(self):
		self.assertEqual(customer_state(True, True, None), (WAITING, True, None))
		self.assertEqual(customer_state(True, False, None), (APPROVED, False, None))

	def test_ai_never_changes_a_decided_customer(self):
		for status in (APPROVED, REJECTED, "", None):
			self.assertIsNotNone(customer_state(False, True, status)[2], status)
		self.assertIsNone(customer_state(False, True, WAITING)[2])

	def test_a_save_never_approves(self):
		self.assertEqual(customer_state(False, False, WAITING), (WAITING, True, None))
		self.assertEqual(customer_state(False, False, REJECTED), (REJECTED, True, None))
		self.assertEqual(customer_state(False, False, ""), (APPROVED, False, None))

	def test_quotation(self):
		self.assertIsNotNone(quotation_refusal(WAITING))
		self.assertIsNotNone(quotation_refusal(REJECTED))
		for status in (APPROVED, "", None):
			self.assertIsNone(quotation_refusal(status))
