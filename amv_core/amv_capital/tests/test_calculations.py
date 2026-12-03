"""AMV Capital - calculation tests (no records are made; safe on a site holding real data).

Run: bench --site <site> run-tests --app amv_core --skip-before-tests
"""

from frappe.tests import UnitTestCase

from amv_core.accounting.balance import to_normal_sign
from amv_core.amv_capital.services.profit_appropriation import interest_on_capital, split_by_percent


class TestSigns(UnitTestCase):
	def test_partner_capital_credit_is_plus(self):
		# ERPNext gives a credit balance as minus; the firm OWES the partner -> plus
		self.assertEqual(to_normal_sign(-955000, "Equity"), 955000)

	def test_overdrawn_partner_is_minus(self):
		# 3 Dec 2026 sandbox test T1: Abhishek's current account 10,000 in debit was shown as +10,000 and a drawing passed
		self.assertEqual(to_normal_sign(10000, "Equity"), -10000)

	def test_bank_debit_is_plus_and_overdraft_minus(self):
		self.assertEqual(to_normal_sign(801760, "Asset"), 801760)
		self.assertEqual(to_normal_sign(-5000, "Asset"), -5000)

	def test_liability_and_income_are_credit_normal(self):
		self.assertEqual(to_normal_sign(-100, "Liability"), 100)
		self.assertEqual(to_normal_sign(-100, "Income"), 100)


class TestProfitSplit(UnitTestCase):
	def test_parts_add_up_exactly(self):
		for amount in (90000, 100000, 1, 0.03, 123456.78):
			shares = split_by_percent(amount, [33.34, 33.33, 33.33])
			self.assertAlmostEqual(sum(shares), amount, places=2)

	def test_deed_shares(self):
		# partnership deed clause 5: 33.34 / 33.33 / 33.33
		self.assertEqual(split_by_percent(90000, [33.34, 33.33, 33.33]), [30006.0, 29997.0, 29997.0])

	def test_zero_amount(self):
		self.assertEqual(split_by_percent(0, [50, 50]), [0, 0])


class TestInterest(UnitTestCase):
	def test_simple_interest(self):
		self.assertEqual(interest_on_capital(955000, 12), 114600.0)

	def test_minus_capital_earns_nothing(self):
		self.assertEqual(interest_on_capital(-10000, 12), 0)
