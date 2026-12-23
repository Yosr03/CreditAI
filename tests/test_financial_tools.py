import json
import unittest

from tools.debt_tool import calculate_debt_capacity
from tools.simulation_tool import simulate_credit


class TestDebtCapacity(unittest.TestCase):

    def test_standard_capacity(self):
        result = calculate_debt_capacity(2500, 200, 0.40)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(
            result["data"]["max_monthly_payment_tnd"], 800
        )

    def test_no_existing_debt(self):
        result = calculate_debt_capacity(3000, 0, 0.40)
        self.assertEqual(
            result["data"]["max_monthly_payment_tnd"], 1200
        )

    def test_exact_debt_limit(self):
        result = calculate_debt_capacity(2500, 1000, 0.40)
        self.assertEqual(
            result["data"]["max_monthly_payment_tnd"], 0
        )
        self.assertFalse(
            result["data"]["has_available_capacity"]
        )

    def test_excessive_debt(self):
        result = calculate_debt_capacity(2500, 1200, 0.40)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(
            result["data"]["max_monthly_payment_tnd"], 0
        )

    def test_zero_income(self):
        result = calculate_debt_capacity(0, 200, 0.40)
        self.assertEqual(result["status"], "invalid_input")

    def test_negative_income(self):
        result = calculate_debt_capacity(-2500, 200, 0.40)
        self.assertEqual(result["status"], "invalid_input")

    def test_negative_debt(self):
        result = calculate_debt_capacity(2500, -200, 0.40)
        self.assertEqual(result["status"], "invalid_input")

    def test_percentage_instead_of_ratio(self):
        result = calculate_debt_capacity(2500, 200, 40)
        self.assertEqual(result["status"], "invalid_input")

    def test_zero_ratio(self):
        result = calculate_debt_capacity(2500, 200, 0)
        self.assertEqual(result["status"], "invalid_input")

    def test_negative_ratio(self):
        result = calculate_debt_capacity(2500, 200, -0.40)
        self.assertEqual(result["status"], "invalid_input")

    def test_ratio_above_one(self):
        result = calculate_debt_capacity(2500, 200, 1.01)
        self.assertEqual(result["status"], "invalid_input")

    def test_invalid_text(self):
        result = calculate_debt_capacity("invalid", 200, 0.40)
        self.assertEqual(result["status"], "invalid_input")

    def test_nan_income(self):
        result = calculate_debt_capacity(
            float("nan"), 200, 0.40
        )
        self.assertEqual(result["status"], "invalid_input")

    def test_infinite_income(self):
        result = calculate_debt_capacity(
            float("inf"), 200, 0.40
        )
        self.assertEqual(result["status"], "invalid_input")

    def test_boolean_input(self):
        result = calculate_debt_capacity(True, 200, 0.40)
        self.assertEqual(result["status"], "invalid_input")

    def test_conservative_rounding(self):
        result = calculate_debt_capacity(1000.001, 0, 0.333)
        self.assertEqual(
            result["data"]["max_monthly_payment_tnd"], 333.0
        )

    def test_response_schema(self):
        result = calculate_debt_capacity(2500, 200, 0.40)

        self.assertEqual(
            set(result),
            {"status", "data", "sources", "message"}
        )

        self.assertTrue(result["sources"])
        self.assertEqual(
            result["sources"][0]["source_type"],
            "calculation"
        )

        json.dumps(result, allow_nan=False)


class TestCreditSimulation(unittest.TestCase):

    def test_direct_simulation(self):
        result = simulate_credit(
            duration_months=180,
            annual_nominal_rate_pct=9,
            amount_tnd=80000
        )

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["data"]["mode"], "direct")
        self.assertAlmostEqual(
            result["data"]["monthly_payment_tnd"],
            811.413,
            places=3
        )

    def test_inverse_simulation(self):
        result = simulate_credit(
            duration_months=180,
            annual_nominal_rate_pct=9,
            target_monthly_payment_tnd=800
        )

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["data"]["mode"], "inverse")
        self.assertAlmostEqual(
            result["data"]["amount_tnd"],
            78874.727,
            places=3
        )

    def test_zero_interest_direct(self):
        result = simulate_credit(12, 0, amount_tnd=12000)

        self.assertEqual(
            result["data"]["monthly_payment_tnd"], 1000
        )
        self.assertEqual(
            result["data"]["total_interest_tnd"], 0
        )

    def test_zero_interest_inverse(self):
        result = simulate_credit(
            12, 0, target_monthly_payment_tnd=1000
        )
        self.assertEqual(
            result["data"]["amount_tnd"], 12000
        )

    def test_zero_target_payment(self):
        result = simulate_credit(
            180, 9, target_monthly_payment_tnd=0
        )

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["data"]["amount_tnd"], 0)

    def test_zero_principal(self):
        result = simulate_credit(180, 9, amount_tnd=0)
        self.assertEqual(result["status"], "invalid_input")

    def test_negative_principal(self):
        result = simulate_credit(180, 9, amount_tnd=-80000)
        self.assertEqual(result["status"], "invalid_input")

    def test_negative_target(self):
        result = simulate_credit(
            180, 9, target_monthly_payment_tnd=-800
        )
        self.assertEqual(result["status"], "invalid_input")

    def test_negative_rate(self):
        result = simulate_credit(180, -9, amount_tnd=80000)
        self.assertEqual(result["status"], "invalid_input")

    def test_zero_duration(self):
        result = simulate_credit(0, 9, amount_tnd=80000)
        self.assertEqual(result["status"], "invalid_input")

    def test_negative_duration(self):
        result = simulate_credit(-12, 9, amount_tnd=80000)
        self.assertEqual(result["status"], "invalid_input")

    def test_fractional_duration(self):
        result = simulate_credit(12.5, 9, amount_tnd=80000)
        self.assertEqual(result["status"], "invalid_input")

    def test_boolean_duration(self):
        result = simulate_credit(True, 9, amount_tnd=80000)
        self.assertEqual(result["status"], "invalid_input")

    def test_missing_amount_and_target(self):
        result = simulate_credit(180, 9)
        self.assertEqual(result["status"], "invalid_input")

    def test_both_amount_and_target(self):
        result = simulate_credit(
            180, 9,
            amount_tnd=80000,
            target_monthly_payment_tnd=800
        )
        self.assertEqual(result["status"], "invalid_input")

    def test_nan_rate(self):
        result = simulate_credit(
            180, float("nan"), amount_tnd=80000
        )
        self.assertEqual(result["status"], "invalid_input")

    def test_infinite_amount(self):
        result = simulate_credit(
            180, 9, amount_tnd=float("inf")
        )
        self.assertEqual(result["status"], "invalid_input")

    def test_excessive_decimal_precision(self):
        result = simulate_credit(
            180, 9, amount_tnd=80000.0001
        )
        self.assertEqual(result["status"], "invalid_input")

    def test_direct_inverse_consistency(self):
        inverse = simulate_credit(
            180, 9, target_monthly_payment_tnd=800
        )

        self.assertEqual(inverse["status"], "ok")

        direct = simulate_credit(
            180, 9,
            amount_tnd=inverse["data"]["amount_tnd"]
        )

        self.assertEqual(direct["status"], "ok")

        self.assertLessEqual(
            direct["data"]["monthly_payment_tnd"], 800
        )

        self.assertAlmostEqual(
            direct["data"]["monthly_payment_tnd"],
            800,
            places=3
        )

    def test_total_repayment_consistency(self):
        result = simulate_credit(180, 9, amount_tnd=80000)
        data = result["data"]

        self.assertAlmostEqual(
            data["total_repayment_tnd"],
            data["amount_tnd"] + data["total_interest_tnd"],
            places=3
        )

    def test_longer_duration_reduces_payment(self):
        short = simulate_credit(120, 9, amount_tnd=80000)
        long = simulate_credit(240, 9, amount_tnd=80000)

        self.assertGreater(
            short["data"]["monthly_payment_tnd"],
            long["data"]["monthly_payment_tnd"]
        )

    def test_higher_rate_increases_payment(self):
        low = simulate_credit(180, 8, amount_tnd=80000)
        high = simulate_credit(180, 10, amount_tnd=80000)

        self.assertLess(
            low["data"]["monthly_payment_tnd"],
            high["data"]["monthly_payment_tnd"]
        )

    def test_fees_and_insurance_excluded(self):
        result = simulate_credit(180, 9, amount_tnd=80000)

        self.assertFalse(result["data"]["fees_included"])
        self.assertFalse(result["data"]["insurance_included"])

    def test_response_schema(self):
        result = simulate_credit(180, 9, amount_tnd=80000)

        self.assertEqual(
            set(result),
            {"status", "data", "sources", "message"}
        )

        self.assertTrue(result["sources"])

        self.assertEqual(
            result["sources"][0]["source_type"],
            "calculation"
        )

        json.dumps(result, allow_nan=False)


class TestFinancialIntegration(unittest.TestCase):

    def test_debt_capacity_to_simulation(self):
        debt = calculate_debt_capacity(2500, 200, 0.40)

        self.assertEqual(debt["status"], "ok")

        capacity = debt["data"]["max_monthly_payment_tnd"]

        simulation = simulate_credit(
            duration_months=180,
            annual_nominal_rate_pct=9,
            target_monthly_payment_tnd=capacity
        )

        self.assertEqual(simulation["status"], "ok")

        self.assertLessEqual(
            simulation["data"]["monthly_payment_tnd"],
            capacity
        )

        self.assertAlmostEqual(
            simulation["data"]["amount_tnd"],
            78874.727,
            places=3
        )

    def test_no_capacity_to_simulation(self):
        debt = calculate_debt_capacity(2500, 1200, 0.40)

        capacity = debt["data"]["max_monthly_payment_tnd"]

        simulation = simulate_credit(
            180, 9,
            target_monthly_payment_tnd=capacity
        )

        self.assertEqual(simulation["status"], "ok")
        self.assertEqual(simulation["data"]["amount_tnd"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
