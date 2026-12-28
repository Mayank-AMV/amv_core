"""AMV Core - approvals in Selling: the rules without a database (they also run on a PC)."""

import json
import unittest

from amv_core.amv_core.setup.selling_rules import (
	APPROVED,
	GROUP,
	GROUP_KEY,
	LISTS,
	REJECTED,
	WAITING,
	approval_rows,
	customer_state,
	list_filter,
	merged_rows,
	quotation_refusal,
)

AI = "ai@example.com"


class TestMenuRows(unittest.TestCase):
	def test_group_first_then_the_four_lists_in_order(self):
		rows = approval_rows(AI, "K")
		self.assertEqual([r["label"] for r in rows], [GROUP, "Customers to approve", "Quotations to approve",
		                                              "Sales Orders to approve", "Sales Invoices to approve"])
		self.assertEqual([r["child"] for r in rows], [0, 1, 1, 1, 1])
		self.assertEqual(json.loads(rows[0]["anchors"]), [{"before": "K"}])
		for row in rows[1:]:
			self.assertEqual(json.loads(row["anchors"]), [{"parent_key": GROUP_KEY}])

	def test_docstatus_is_text(self):
		# a number 0 is dropped from a list filter (found 3 Dec 2026)
		for _label, doctype, _icon in LISTS[1:]:
			self.assertIn([doctype, "docstatus", "=", "0"], list_filter(doctype, AI))
			self.assertIn([doctype, "owner", "=", AI], list_filter(doctype, AI))

	def test_a_missing_type_is_left_out(self):
		self.assertEqual(len(approval_rows(AI, "K", ["Quotation"])), 2)

	def test_no_customer_line_still_gives_a_group(self):
		self.assertEqual(json.loads(approval_rows(AI, None)[0]["anchors"]), [])

	def test_running_twice_changes_nothing(self):
		once = merged_rows([], approval_rows(AI, "K"))
		self.assertEqual(merged_rows(once, approval_rows(AI, "K")), once)

	def test_own_changes_of_the_site_stay(self):
		mine = {"added": 0, "link_to": "Sales Order", "hidden": 1, "anchors": "[]"}
		self.assertEqual(merged_rows([mine], approval_rows(AI, "K"))[-1], mine)
		# a layer without anchors is read as one arrangement: ours then carry none and come first
		plain = {"added": 1, "label": "My own link", "url": "/x", "anchors": None}
		rows = merged_rows([plain], approval_rows(AI, "K"))
		self.assertEqual(rows[-1], plain)
		self.assertFalse(any("anchors" in r for r in rows[:-1]))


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
