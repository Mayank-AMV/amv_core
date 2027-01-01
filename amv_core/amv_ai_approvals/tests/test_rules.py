"""How the approvals pages look - the rules without a database (they also run on a PC), on a sample area."""

import json
import unittest

from amv_core.amv_ai_approvals.areas import Area, Waiting
from amv_core.amv_ai_approvals.page_rules import card_values, menu_line, merged_rows, page_lines, page_values, waiting_filter

AI = "ai@example.com"
WAITING = "Waiting for approval"
SAMPLE = Area(menu="Selling", module="Selling", page="Selling Approvals", above="Customer", waiting=(
	Waiting("Customers to approve", "Customer", ("lantav_approval", WAITING)),
	Waiting("Quotations to approve", "Quotation"),
))


class TestPage(unittest.TestCase):
	def test_every_block_has_its_row(self):
		for area in (SAMPLE,):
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
		page = page_values(SAMPLE, SAMPLE.waiting, AI)
		for w, row in zip(SAMPLE.waiting, page["quick_lists"], strict=True):
			self.assertEqual(card_values(w, AI)["filters_json"], row["quick_list_filter"])

	def test_what_waits(self):
		customer, quotation = SAMPLE.waiting[:2]
		self.assertEqual(waiting_filter(customer, AI), [["Customer", "lantav_approval", "=", WAITING, False]])
		# docstatus is text: a number 0 is dropped from a list filter (found 3 Dec 2026)
		self.assertEqual(waiting_filter(quotation, AI), [["Quotation", "docstatus", "=", "0", False], ["Quotation", "owner", "=", AI, False]])


class TestMenuLine(unittest.TestCase):
	def test_one_line_above_its_place(self):
		line = menu_line(SAMPLE, "K")
		self.assertEqual((line["label"], line["link_to"], line["child"]), ("Approvals", "Selling Approvals", 0))
		self.assertEqual(json.loads(line["anchors"]), [{"before": "K"}])
		self.assertEqual(json.loads(menu_line(SAMPLE, None)["anchors"]), [])

	def test_running_twice_changes_nothing(self):
		once = merged_rows([], menu_line(SAMPLE, "K"), SAMPLE)
		self.assertEqual(merged_rows(once, menu_line(SAMPLE, "K"), SAMPLE), once)

	def test_a_module_may_add_its_pages_under_the_line(self):
		area = SAMPLE._replace(line="Selling Approvals", pages=(("Shelf", "shelf", "box"), ("Desk", "desk-page", "box")))
		rows = merged_rows([], menu_line(area, "K"), area, page_lines(area, "K"))
		self.assertEqual([(r["item_type"], r["link_to"], r["label"]) for r in rows],
		                 [("Workspace", "Selling Approvals", "Selling Approvals"), ("Page", "shelf", "Shelf"), ("Page", "desk-page", "Desk")])
		self.assertEqual({r["anchors"] for r in rows}, {'[{"before": "K"}]'})
		self.assertEqual(merged_rows(rows, menu_line(area, "K"), area, page_lines(area, "K")), rows)  # running twice changes nothing

	def test_the_first_version_goes(self):
		old = [{"added": 1, "key": "amv_approvals", "label": "Approvals", "anchors": "[]"},
		       {"added": 1, "label": "Quotations to approve", "link_to": "Quotation", "anchors": "[]"}]
		self.assertEqual(merged_rows(old, menu_line(SAMPLE, "K"), SAMPLE), [menu_line(SAMPLE, "K")])

	def test_own_changes_of_the_site_stay(self):
		mine = {"added": 0, "link_to": "Sales Order", "hidden": 1, "anchors": "[]"}
		self.assertEqual(merged_rows([mine], menu_line(SAMPLE, "K"), SAMPLE), [menu_line(SAMPLE, "K"), mine])
		# a layer without anchors is read as one arrangement: ours then carries none and comes first
		plain = {"added": 1, "label": "My own link", "url": "/x", "anchors": None}
		rows = merged_rows([plain], menu_line(SAMPLE, "K"), SAMPLE)
		self.assertEqual(rows[1], plain)
		self.assertNotIn("anchors", rows[0])
