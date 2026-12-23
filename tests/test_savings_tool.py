import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from tools.savings_tool import get_savings_plans
from tools.simulation_tool import simulate_credit
from tools.debt_tool import calculate_debt_capacity


FIXTURE = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "savings_plans_snapshot.csv"
)


class TestSavingsTool(unittest.TestCase):

    def setUp(self):
        patcher = patch(
            "tools.savings_tool.SAVINGS_PATH",
            FIXTURE
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_all_plans(self):
        result = get_savings_plans()
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["data"]["count"], 27)

    def test_four_year_plans(self):
        result = get_savings_plans(48)
        self.assertEqual(result["data"]["count"], 9)

    def test_five_year_plans(self):
        result = get_savings_plans(60)
        self.assertEqual(result["data"]["count"], 9)

    def test_six_year_plans(self):
        result = get_savings_plans(72)
        self.assertEqual(result["data"]["count"], 9)

    def test_category_filter(self):
        result = get_savings_plans(category="K")
        self.assertEqual(result["data"]["count"], 3)

    def test_category_normalization(self):
        result = get_savings_plans(category=" k ")
        self.assertEqual(result["data"]["count"], 3)

    def test_exact_plan(self):
        result = get_savings_plans(48, "K")

        self.assertEqual(result["data"]["count"], 1)

        plan = result["data"]["plans"][0]

        self.assertEqual(plan["plan_id"], "PEL_4_K")
        self.assertEqual(plan["min_monthly_savings_tnd"], 182)
        self.assertEqual(plan["normal_credit_tnd"], 28500)
        self.assertEqual(plan["complementary_credit_tnd"], 28500)

    def test_budget_filter(self):
        result = get_savings_plans(
            savings_duration_months=48,
            monthly_savings_tnd=200
        )

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["data"]["count"], 5)

        for plan in result["data"]["plans"]:
            self.assertLessEqual(
                plan["min_monthly_savings_tnd"], 200
            )

    def test_budget_boundary(self):
        result = get_savings_plans(48, "K", 182)
        self.assertEqual(result["status"], "ok")

    def test_budget_below_boundary(self):
        result = get_savings_plans(48, "K", 181.999)
        self.assertEqual(result["status"], "not_found")

    def test_zero_budget(self):
        result = get_savings_plans(monthly_savings_tnd=0)
        self.assertEqual(result["status"], "not_found")

    def test_negative_budget(self):
        result = get_savings_plans(monthly_savings_tnd=-100)
        self.assertEqual(result["status"], "invalid_input")

    def test_nan_budget(self):
        result = get_savings_plans(
            monthly_savings_tnd=float("nan")
        )
        self.assertEqual(result["status"], "invalid_input")

    def test_boolean_budget(self):
        result = get_savings_plans(monthly_savings_tnd=True)
        self.assertEqual(result["status"], "invalid_input")

    def test_invalid_budget_precision(self):
        result = get_savings_plans(monthly_savings_tnd=100.0001)
        self.assertEqual(result["status"], "invalid_input")

    def test_zero_duration(self):
        result = get_savings_plans(0)
        self.assertEqual(result["status"], "invalid_input")

    def test_boolean_duration(self):
        result = get_savings_plans(True)
        self.assertEqual(result["status"], "invalid_input")

    def test_fractional_duration(self):
        result = get_savings_plans(48.5)
        self.assertEqual(result["status"], "invalid_input")

    def test_unsupported_duration(self):
        result = get_savings_plans(36)
        self.assertEqual(result["status"], "not_found")

    def test_unknown_category(self):
        result = get_savings_plans(category="Z")
        self.assertEqual(result["status"], "not_found")

    def test_empty_category(self):
        result = get_savings_plans(category="")
        self.assertEqual(result["status"], "invalid_input")

    def test_published_rates(self):
        result = get_savings_plans()

        for plan in result["data"]["plans"]:

            self.assertEqual(
                plan["normal_annual_rate_pct"], 5.0
            )

            self.assertEqual(
                plan["complementary_annual_rate_pct"], 5.75
            )

            self.assertEqual(
                plan["max_repayment_months"], 300
            )

            self.assertIsNone(
                plan["rate_effective_date"]
            )

    def test_largest_listed_plan(self):
        result = get_savings_plans(72, "P")

        plan = result["data"]["plans"][0]

        self.assertEqual(plan["normal_credit_tnd"], 134000)

        self.assertEqual(
            plan["complementary_credit_tnd"], 97000
        )

        self.assertEqual(
            plan["combined_listed_credit_tnd"], 231000
        )

    def test_source_traceability(self):
        result = get_savings_plans(48, "K")

        source = result["sources"][0]

        self.assertEqual(source["source_id"], "SRC002")
        self.assertEqual(source["reference"], "PEL_4_K")
        self.assertFalse(source["is_synthetic"])

    def test_no_automatic_eligibility(self):
        result = get_savings_plans(48, "K")

        self.assertFalse(
            result["data"]["eligibility_confirmed"]
        )

        self.assertIsNone(
            result["data"][
                "complementary_independent_availability"
            ]
        )

    def test_response_schema(self):
        result = get_savings_plans(48, "K")

        self.assertEqual(
            set(result),
            {"status", "data", "sources", "message"}
        )

        json.dumps(result, allow_nan=False)

    def test_missing_dataset(self):
        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "missing.csv"

            with patch(
                "tools.savings_tool.SAVINGS_PATH", path
            ):
                result = get_savings_plans()

        self.assertEqual(result["status"], "error")

    def test_invalid_dataset(self):
        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "invalid.csv"

            path.write_text(
                "invalid_column\nvalue\n",
                encoding="utf-8"
            )

            with patch(
                "tools.savings_tool.SAVINGS_PATH", path
            ):
                result = get_savings_plans()

        self.assertEqual(result["status"], "error")

    def test_normal_credit_simulation(self):
        result = get_savings_plans(48, "K")
        plan = result["data"]["plans"][0]

        simulation = simulate_credit(
            240,
            plan["normal_annual_rate_pct"],
            amount_tnd=plan["normal_credit_tnd"]
        )

        self.assertEqual(simulation["status"], "ok")

        self.assertGreater(
            simulation["data"]["monthly_payment_tnd"], 0
        )

    def test_combined_credit_simulation(self):
        result = get_savings_plans(48, "K")
        plan = result["data"]["plans"][0]

        normal = simulate_credit(
            240,
            plan["normal_annual_rate_pct"],
            amount_tnd=plan["normal_credit_tnd"]
        )

        complementary = simulate_credit(
            240,
            plan["complementary_annual_rate_pct"],
            amount_tnd=plan["complementary_credit_tnd"]
        )

        self.assertEqual(normal["status"], "ok")
        self.assertEqual(complementary["status"], "ok")

        combined_payment = (
            normal["data"]["monthly_payment_tnd"]
            + complementary["data"]["monthly_payment_tnd"]
        )

        debt = calculate_debt_capacity(2500, 200, 0.40)

        self.assertEqual(debt["status"], "ok")

        self.assertLessEqual(
            combined_payment,
            debt["data"]["max_monthly_payment_tnd"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
