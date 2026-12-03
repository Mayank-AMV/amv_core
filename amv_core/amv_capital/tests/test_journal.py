"""AMV Capital 0.4.0 - linked Journal Entry + CC numbering (no records are made; safe on a site holding real data).

Run: bench --site <site> run-tests --app amv_core --skip-before-tests
"""

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_capital.services.journal import utr_from_remarks, voucher_type_for
from amv_core.amv_capital.services.renumber import plan_new_names


class TestVoucherType(UnitTestCase):
	def test_bank_account_makes_a_bank_entry(self):
		self.assertEqual(voucher_type_for("Bank"), "Bank Entry")

	def test_cash_account_makes_a_cash_entry(self):
		self.assertEqual(voucher_type_for("Cash"), "Cash Entry")


class TestUtrFromRemarks(UnitTestCase):
	def test_inft_reference_found(self):
		self.assertEqual(utr_from_remarks("Capital from partner INFT ABC0012345 bank"), "ABC0012345")

	def test_neft_and_utr(self):
		self.assertEqual(utr_from_remarks("NEFT/HDFCN52026120312345"), "HDFCN52026120312345")
		self.assertEqual(utr_from_remarks("utr: 512345678901"), "512345678901")

	def test_nothing_found(self):
		self.assertIsNone(utr_from_remarks("capital brought in"))
		self.assertIsNone(utr_from_remarks(None))


class TestRenumber(UnitTestCase):
	def test_first_entries_numbered_by_year_in_number_order(self):
		plan, counters = plan_new_names(
			[
				{"name": 3, "posting_date": "2026-10-21", "amended_from": None},
				{"name": 1, "posting_date": "2026-07-22", "amended_from": None},
				{"name": 2, "posting_date": "2026-08-01", "amended_from": None},
			]
		)
		self.assertEqual(plan, [("1", "CC-2026-00001"), ("2", "CC-2026-00002"), ("3", "CC-2026-00003")])
		self.assertEqual(counters, {"CC-2026-": 3})

	def test_amended_copies_take_minus_1_minus_2_and_no_number(self):
		plan, counters = plan_new_names(
			[
				{"name": 39, "posting_date": "2026-12-03", "amended_from": None},
				{"name": 40, "posting_date": "2026-12-03", "amended_from": 39},
				{"name": 41, "posting_date": "2026-12-03", "amended_from": 40},
				{"name": 42, "posting_date": "2026-12-03", "amended_from": None},
			]
		)
		self.assertEqual(
			plan,
			[("39", "CC-2026-00001"), ("40", "CC-2026-00001-1"), ("41", "CC-2026-00001-2"), ("42", "CC-2026-00002")],
		)
		self.assertEqual(counters, {"CC-2026-": 2})

	def test_missing_original_gets_a_number(self):
		plan, _ = plan_new_names([{"name": 7, "posting_date": "2027-04-02", "amended_from": 5}])
		self.assertEqual(plan, [("7", "CC-2027-00001")])


class TestDoctypeShape(UnitTestCase):
	def test_capital_contribution_numbering_and_fields(self):
		meta = frappe.get_meta("Capital Contribution")
		self.assertEqual(meta.autoname, "naming_series:")
		for f in ("reference_no", "reference_date", "journal_entry", "naming_series"):
			self.assertTrue(meta.has_field(f), f)
		self.assertTrue(meta.get_field("journal_entry").no_copy)

	def test_drawings_fields(self):
		meta = frappe.get_meta("Drawings")
		for f in ("reference_no", "reference_date", "journal_entry"):
			self.assertTrue(meta.has_field(f), f)
		self.assertTrue(meta.get_field("journal_entry").no_copy)
