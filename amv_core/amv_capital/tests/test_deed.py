"""AMV Capital 0.4.0 wave 3 - Partnership Deed, interest by days, remuneration limit, TDS, loss sharing (no records are made;
safe on a site holding real data).

Run: bench --site <site> run-tests --app amv_core --skip-before-tests
"""

from frappe.tests import UnitTestCase

from amv_core.amv_capital.services.deed import deed_problems, periods_overlap
from amv_core.amv_capital.services.partner_charges import (
	cap_to_profit,
	capital_days,
	interest_from_capital_days,
	legal_max_remuneration,
	months_in_period,
	remuneration_for,
	tds_due,
)
from amv_core.amv_capital.services.profit_appropriation import amount_problem, split_by_percent

ROWS = [
	{"partner": "A", "profit_share": 33.34, "loss_share": 33.34, "working_partner": 1, "remuneration_method": "None"},
	{"partner": "B", "profit_share": 33.33, "loss_share": 33.33},
	{"partner": "C", "profit_share": 33.33, "loss_share": 33.33},
]


class TestDeedTerms(UnitTestCase):
	def test_signed_deed_is_fine(self):
		self.assertEqual(deed_problems(ROWS, 12, 12), [])

	def test_rate_above_ceiling_refused(self):
		self.assertTrue(any("must be between 0 and the deed's ceiling" in p for p in deed_problems(ROWS, 13, 12)))

	def test_ceiling_above_law_refused(self):
		self.assertTrue(any("ceiling must be between 0 and 12" in p for p in deed_problems(ROWS, 12, 15)))

	def test_shares_must_total_100(self):
		bad = [dict(ROWS[0], profit_share=40), ROWS[1], ROWS[2]]
		self.assertTrue(any("Profit shares add up" in p for p in deed_problems(bad, 12, 12)))

	def test_remuneration_only_for_working_partner(self):
		bad = [ROWS[0], dict(ROWS[1], remuneration_method="Legal maximum"), ROWS[2]]
		self.assertTrue(any("only to a working partner" in p for p in deed_problems(bad, 12, 12)))

	def test_fixed_needs_amount(self):
		bad = [dict(ROWS[0], remuneration_method="Fixed per month"), ROWS[1], ROWS[2]]
		self.assertTrue(any("monthly remuneration" in p for p in deed_problems(bad, 12, 12)))

	def test_periods_overlap(self):
		self.assertTrue(periods_overlap("2026-05-05", None, "2027-04-01", "2028-03-31"))
		self.assertFalse(periods_overlap("2026-04-01", "2027-03-31", "2027-04-01", None))


class TestInterestByDays(UnitTestCase):
	def test_money_brought_mid_year_earns_from_its_date(self):
		# 7,50,000 brought on 21 Oct 2026 -> 162 days to 31 Mar 2027 at 12 % = 39,945.21
		cd = capital_days(0, [("2026-10-21", 750000)], "2026-04-01", "2027-03-31")
		self.assertEqual(cd, 750000 * 162)
		self.assertEqual(interest_from_capital_days(cd, 12), 39945.21)

	def test_full_year_opening_balance(self):
		cd = capital_days(100000, [], "2026-04-01", "2027-03-31")
		self.assertEqual(interest_from_capital_days(cd, 12), 12000.0)

	def test_minus_capital_earns_nothing(self):
		self.assertEqual(capital_days(-5000, [], "2026-04-01", "2026-04-30"), 0)

	def test_withdrawal_lowers_balance_from_its_date(self):
		# 1,00,000 for 10 days, then 40,000 for 20 days (April)
		self.assertEqual(capital_days(100000, [("2026-04-11", -60000)], "2026-04-01", "2026-04-30"), 100000 * 10 + 40000 * 20)


class TestOnlyOutOfProfit(UnitTestCase):
	def test_below_profit_unchanged(self):
		self.assertEqual(cap_to_profit([1000, 500], 5000), [1000, 500])

	def test_cut_in_proportion(self):
		self.assertEqual(cap_to_profit([3000, 1000], 2000), [1500, 500])

	def test_loss_year_no_interest(self):
		self.assertEqual(cap_to_profit([3000, 1000], -25000), [0, 0])


class TestRemuneration(UnitTestCase):
	def test_legal_max_slabs(self):
		self.assertEqual(legal_max_remuneration(-100000), 300000)  # loss: 3,00,000
		self.assertEqual(legal_max_remuneration(200000), 300000)  # 90 % = 1,80,000 < 3,00,000
		self.assertEqual(legal_max_remuneration(500000), 450000)  # 90 %
		self.assertEqual(legal_max_remuneration(1000000), 780000)  # 5,40,000 + 60 % of 4,00,000

	def test_pro_rata_months(self):
		self.assertEqual(legal_max_remuneration(200000, 6), 150000)
		self.assertEqual(months_in_period("2026-04-01", "2027-03-31"), 12)
		self.assertEqual(months_in_period("2026-05-05", "2027-03-31"), 11)

	def test_methods(self):
		self.assertEqual(remuneration_for("None", 50000, 12, 300000), 0)
		self.assertEqual(remuneration_for("Fixed per month", 20000, 12, 300000), 240000)
		self.assertEqual(remuneration_for("Legal maximum", 0, 12, 300000), 300000)
		self.assertEqual(remuneration_for("Lower of fixed and legal maximum", 30000, 12, 300000), 300000)


class TestTds(UnitTestCase):
	def test_below_threshold(self):
		self.assertEqual(tds_due(20000, 0, 0), 0)

	def test_above_threshold_whole_amount(self):
		self.assertEqual(tds_due(39945.21, 0, 0), 3995)

	def test_crossing_later_in_year_catches_up(self):
		# 15,000 earlier (no TDS), 10,000 now -> 10 % of 25,000
		self.assertEqual(tds_due(10000, 15000, 0), 2500)


class TestCapitalStatementLines(UnitTestCase):
	def test_lines(self):
		from amv_core.amv_capital.report.partners_capital_statement.partners_capital_statement import classify

		self.assertEqual(classify("cap", 50000, "contribution"), "cap_in")
		self.assertEqual(classify("cur", -2000, "drawings"), "cur_drawn")
		self.assertEqual(classify("cap", 500, "transfer"), "cap_transfer")
		self.assertEqual(classify("cur", -9999, "appropriation"), "cur_share")
		self.assertEqual(classify("cur", 10, None), "cur_other")


class TestLossSharing(UnitTestCase):
	def test_loss_split_adds_up(self):
		parts = split_by_percent(-100000, [33.34, 33.33, 33.33])
		self.assertEqual(parts, [-33340.0, -33330.0, -33330.0])
		self.assertEqual(round(sum(parts), 2), -100000)

	def test_amount_sign_must_match_balance(self):
		self.assertIsNone(amount_problem(-5000, -8000))
		self.assertIn("both be a profit", amount_problem(5000, -8000))
		self.assertIn("cannot be more", amount_problem(-9000, -8000))
