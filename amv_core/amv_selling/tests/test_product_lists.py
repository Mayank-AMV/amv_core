"""The lists of the window "Choose product" (no database)."""

import unittest

from amv_core.amv_selling.product_lists import narrow

ROWS = [dict(zip(("brand", "division", "category", "range", "product", "id"), r, strict=True)) for r in (
	("One", "Furniture", "Beds", "", "Alpha", "a1"),
	("One", "Furniture", "Beds", "", "Alpha", "a2"),
	("One", "Furniture", "Beds", "Row", "Beta", "b1"),
	("One", "Furniture", "Stools", "", "Alpha", "s1"),
	("One", "Storage", "Wardrobes", "Row", "Gamma", "g1"),
	("Two", "Lights", "Lamps", "", "Delta", "d1"),
)]


class TestNarrow(unittest.TestCase):
	def test_nothing_chosen(self):
		out = narrow(ROWS, {})
		self.assertEqual(out["lists"]["brand"], ["One", "Two"])
		self.assertEqual(out["lists"]["product"], ["Alpha", "Beta", "Delta", "Gamma"])
		self.assertEqual((set(out["at"].values()), out["rows"]), ({""}, []))

	def test_each_list_fits_the_levels_before_it(self):
		out = narrow(ROWS, {"brand": "One", "division": "Furniture"}, "division")
		self.assertEqual(out["lists"]["division"], ["Furniture", "Storage"])
		self.assertEqual(out["lists"]["category"], ["Beds", "Stools"])

	def test_the_only_fitting_value_is_filled(self):
		out = narrow(ROWS, {"product": "Gamma"}, "product")
		self.assertEqual(out["at"], {"brand": "One", "division": "Storage", "category": "Wardrobes", "range": "Row", "product": "Gamma"})
		self.assertEqual([r["id"] for r in out["rows"]], ["g1"])
		self.assertEqual(narrow(ROWS, {"brand": "Two"}, "brand")["at"]["product"], "Delta")

	def test_a_name_in_two_types_is_not_guessed(self):
		out = narrow(ROWS, {"product": "Alpha"}, "product")
		self.assertEqual((out["at"]["division"], out["at"]["category"], out["rows"]), ("Furniture", "", []))
		self.assertEqual([r["id"] for r in narrow(ROWS, {**out["at"], "category": "Beds"}, "category")["rows"]], ["a1", "a2"])

	def test_the_last_choice_wins(self):
		out = narrow(ROWS, {"brand": "One", "division": "Storage", "category": "Beds", "product": "Beta"}, "division")
		self.assertEqual(out["at"], {"brand": "One", "division": "Storage", "category": "Wardrobes", "range": "Row", "product": "Gamma"})

	def test_a_range_runs_through_the_types_and_is_never_needed(self):
		out = narrow(ROWS, {"range": "Row"}, "range")
		self.assertEqual((out["at"]["brand"], out["at"]["division"], out["lists"]["range"]), ("One", "", ["Row"]))
		beds = narrow(ROWS, {"category": "Beds"}, "category")
		self.assertEqual((beds["at"]["range"], beds["lists"]["product"]), ("", ["Alpha", "Beta"]))  # not filled: Alpha has none
		self.assertEqual([r["id"] for r in narrow(ROWS, {**beds["at"], "product": "Alpha"}, "product")["rows"]], ["a1", "a2"])

	def test_unknown_values_are_dropped(self):
		self.assertEqual(narrow(ROWS, {"brand": "Nobody"}, "brand")["at"]["brand"], "")
		self.assertEqual(narrow([], {"brand": "One"})["rows"], [])
