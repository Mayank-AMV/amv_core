"""Approvals - the rules without a database (they also run on a PC)."""

import json
import unittest

from amv_core.approvals.areas import AREAS, SELLING
from amv_core.approvals.customer_rules import APPROVED, REJECTED, WAITING, customer_state, quotation_refusal
from amv_core.approvals.page_rules import card_values, menu_line, merged_rows, page_values, waiting_filter

AI = "ai@example.com"


class TestAreas(unittest.TestCase):
	def test_names_stand_once(self):
		pages = [a.page for a in AREAS]
		labels = [w.label for a in AREAS for w in a.waiting]
		types = [w.doctype for a in AREAS for w in a.waiting]
		for names in (pages, labels, types):  # a page and a count card are found by name; a type is approved in one place
			self.assertEqual(len(names), len(set(names)), names)

	def test_selling(self):
		self.assertEqual([w.doctype for w in SELLING.waiting], ["Customer", "Quotation", "Sales Order", "Sales Invoice"])
		self.assertEqual(SELLING.waiting[0].mark, ("lantav_approval", WAITING))


class TestPage(unittest.TestCase):
	def test_every_block_has_its_row(self):
		for area in AREAS:
			page = page_values(area, area.waiting, AI)
			blocks = json.loads(page["content"])
			labels = [w.label for w in area.waiting]
			self.assertEqual([b["data"]["number_card_name"] for b in blocks if b["type"] == "number_card"], labels)
			self.assertEqual([b["data"]["quick_list_name"] for b in blocks if b["type"] == "quick_list"], labels)
			self.assertEqual([row["label"] for row in page["number_cards"]], labels)
			self.assertEqual([row["label"] for row in page["quick_lists"]], labels)
			self.assertEqual(len({b["id"] for b in blocks}), len(blocks))
			self.assertEqual((page["module"], page["public"]), (area.module, 1))

	def test_number_and_list_show_the_same(self):
		page = page_values(SELLING, SELLING.waiting, AI)
		for w, row in zip(SELLING.waiting, page["quick_lists"], strict=True):
			self.assertEqual(card_values(w, AI)["filters_json"], row["quick_list_filter"])

	def test_what_waits(self):
		customer, quotation = SELLING.waiting[:2]
		self.assertEqual(waiting_filter(customer, AI), [["Customer", "lantav_approval", "=", WAITING, False]])
		# docstatus is text: a number 0 is dropped from a list filter (found 3 Dec 2026)
		self.assertEqual(waiting_filter(quotation, AI), [["Quotation", "docstatus", "=", "0", False], ["Quotation", "owner", "=", AI, False]])


class TestMenuLine(unittest.TestCase):
	def test_one_line_above_its_place(self):
		line = menu_line(SELLING, "K")
		self.assertEqual((line["label"], line["link_to"], line["child"]), ("Approvals", "Selling Approvals", 0))
		self.assertEqual(json.loads(line["anchors"]), [{"before": "K"}])
		self.assertEqual(json.loads(menu_line(SELLING, None)["anchors"]), [])

	def test_running_twice_changes_nothing(self):
		once = merged_rows([], menu_line(SELLING, "K"), SELLING)
		self.assertEqual(merged_rows(once, menu_line(SELLING, "K"), SELLING), once)

	def test_the_first_version_goes(self):
		old = [{"added": 1, "key": "amv_approvals", "label": "Approvals", "anchors": "[]"},
		       {"added": 1, "label": "Quotations to approve", "link_to": "Quotation", "anchors": "[]"}]
		self.assertEqual(merged_rows(old, menu_line(SELLING, "K"), SELLING), [menu_line(SELLING, "K")])

	def test_own_changes_of_the_site_stay(self):
		mine = {"added": 0, "link_to": "Sales Order", "hidden": 1, "anchors": "[]"}
		self.assertEqual(merged_rows([mine], menu_line(SELLING, "K"), SELLING), [menu_line(SELLING, "K"), mine])
		# a layer without anchors is read as one arrangement: ours then carries none and comes first
		plain = {"added": 1, "label": "My own link", "url": "/x", "anchors": None}
		rows = merged_rows([plain], menu_line(SELLING, "K"), SELLING)
		self.assertEqual(rows[1], plain)
		self.assertNotIn("anchors", rows[0])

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
