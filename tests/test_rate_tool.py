import csv
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from tools.rate_tool import get_credit_rates
from tools.simulation_tool import simulate_credit


FIXTURE = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "credit_rates_test.csv"
)


class TestRateTool(unittest.TestCase):

    def setUp(self):
        patcher = patch(
            "tools.rate_tool.RATES_PATH",
            FIXTURE
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_known_amount(self):
        result = get_credit_rates("HOME_DIRECT", 180, 80000)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(
            result["data"]["rate_bands"][0]["annual_nominal_rate_pct"],
            9.0
        )

    def test_unknown_amount(self):
        result = get_credit_rates("HOME_DIRECT", 180)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["data"]["rate_bands"]), 3)

    def test_second_product(self):
        result = get_credit_rates("HOME_SAVINGS", 180, 80000)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(
            result["data"]["rate_bands"][0]["annual_nominal_rate_pct"],
            7.0
        )

    def test_lower_boundary(self):
        result = get_credit_rates("HOME_DIRECT", 180, 20000)
        self.assertEqual(result["status"], "ok")

    def test_internal_boundary(self):
        result = get_credit_rates("HOME_DIRECT", 180, 50000)
        self.assertEqual(
            result["data"]["rate_bands"][0]["annual_nominal_rate_pct"],
            9.0
        )

    def test_before_internal_boundary(self):
        result = get_credit_rates(
            "HOME_DIRECT", 180, 49999.999
        )
        self.assertEqual(
            result["data"]["rate_bands"][0]["annual_nominal_rate_pct"],
            9.5
        )

    def test_final_boundary(self):
        result = get_credit_rates("HOME_DIRECT", 180, 200000)
        self.assertEqual(result["status"], "ok")
        self.assertTrue(
            result["data"]["rate_bands"][0]["upper_bound_inclusive"]
        )

    def test_above_final_boundary(self):
        result = get_credit_rates(
            "HOME_DIRECT", 180, 200000.001
        )
        self.assertEqual(result["status"], "not_found")

    def test_below_minimum(self):
        result = get_credit_rates("HOME_DIRECT", 180, 10000)
        self.assertEqual(result["status"], "not_found")

    def test_unknown_product(self):
        result = get_credit_rates("UNKNOWN", 180)
        self.assertEqual(result["status"], "not_found")

    def test_unsupported_duration(self):
        result = get_credit_rates("HOME_DIRECT", 360)
        self.assertEqual(result["status"], "not_found")

    def test_minimum_duration(self):
        result = get_credit_rates("HOME_DIRECT", 60)
        self.assertEqual(result["status"], "ok")

    def test_maximum_duration(self):
        result = get_credit_rates("HOME_DIRECT", 240)
        self.assertEqual(result["status"], "ok")

    def test_zero_duration(self):
        result = get_credit_rates("HOME_DIRECT", 0)
        self.assertEqual(result["status"], "invalid_input")

    def test_boolean_duration(self):
        result = get_credit_rates("HOME_DIRECT", True)
        self.assertEqual(result["status"], "invalid_input")

    def test_fractional_duration(self):
        result = get_credit_rates("HOME_DIRECT", 12.5)
        self.assertEqual(result["status"], "invalid_input")

    def test_negative_amount(self):
        result = get_credit_rates("HOME_DIRECT", 180, -100)
        self.assertEqual(result["status"], "invalid_input")

    def test_nan_amount(self):
        result = get_credit_rates(
            "HOME_DIRECT", 180, float("nan")
        )
        self.assertEqual(result["status"], "invalid_input")

    def test_invalid_precision(self):
        result = get_credit_rates(
            "HOME_DIRECT", 180, 80000.0001
        )
        self.assertEqual(result["status"], "invalid_input")

    def test_empty_product(self):
        result = get_credit_rates("", 180)
        self.assertEqual(result["status"], "invalid_input")

    def test_product_normalization(self):
        result = get_credit_rates(" home_direct ", 180)
        self.assertEqual(result["status"], "ok")

    def test_synthetic_provenance(self):
        result = get_credit_rates("HOME_DIRECT", 180)
        self.assertTrue(result["data"]["is_synthetic"])
        self.assertTrue(
            all(source["is_synthetic"] for source in result["sources"])
        )

    def test_response_schema(self):
        result = get_credit_rates("HOME_DIRECT", 180)
        self.assertEqual(
            set(result),
            {"status", "data", "sources", "message"}
        )
        json.dumps(result, allow_nan=False)

    def test_missing_dataset(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.csv"

            with patch("tools.rate_tool.RATES_PATH", path):
                result = get_credit_rates("HOME_DIRECT", 180)

        self.assertEqual(result["status"], "error")

    def test_invalid_dataset(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.csv"
            path.write_text("invalid_column\nvalue\n", encoding="utf-8")

            with patch("tools.rate_tool.RATES_PATH", path):
                result = get_credit_rates("HOME_DIRECT", 180)

        self.assertEqual(result["status"], "error")

    def test_overlapping_bands(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "overlap.csv"

            with FIXTURE.open(encoding="utf-8") as file:
                reader = csv.DictReader(file)
                fields = reader.fieldnames
                rows = list(reader)

            rows[1]["min_amount_tnd"] = "40000"

            with path.open(
                "w", encoding="utf-8", newline=""
            ) as file:
                writer = csv.DictWriter(file, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)

            with patch("tools.rate_tool.RATES_PATH", path):
                result = get_credit_rates("HOME_DIRECT", 180)

        self.assertEqual(result["status"], "error")

    def test_rate_to_simulation(self):
        rates = get_credit_rates("HOME_DIRECT", 180, 80000)
        self.assertEqual(rates["status"], "ok")

        rate = rates["data"]["rate_bands"][0][
            "annual_nominal_rate_pct"
        ]

        simulation = simulate_credit(
            180, rate, amount_tnd=80000
        )

        self.assertEqual(simulation["status"], "ok")
        self.assertAlmostEqual(
            simulation["data"]["monthly_payment_tnd"],
            811.413,
            places=3
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
