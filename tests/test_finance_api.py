"""Tests des endpoints financiers avec les véritables outils."""

import unittest

from fastapi.testclient import TestClient

from api.server import app


client = TestClient(app)


class TestFinanceAPI(unittest.TestCase):

    def test_direct_simulation(self):
        result = client.post("/api/finance/simulate", json={
            "amount_tnd": 80000,
            "duration_months": 180,
            "annual_nominal_rate_pct": 9,
        })

        self.assertEqual(result.status_code, 200)

        payload = result.json()

        self.assertEqual(payload["status"], "ok")

        self.assertAlmostEqual(
            payload["data"]["monthly_payment_tnd"],
            811.413,
            places=3,
        )

        self.assertTrue(payload["sources"])

    def test_zero_interest(self):
        result = client.post("/api/finance/simulate", json={
            "amount_tnd": 12000,
            "duration_months": 12,
            "annual_nominal_rate_pct": 0,
        })

        self.assertEqual(result.status_code, 200)

        self.assertAlmostEqual(
            result.json()["data"]["monthly_payment_tnd"],
            1000,
            places=3,
        )

    def test_invalid_duration(self):
        result = client.post("/api/finance/simulate", json={
            "amount_tnd": 80000,
            "duration_months": 0,
            "annual_nominal_rate_pct": 9,
        })

        self.assertEqual(result.status_code, 422)

    def test_fractional_duration(self):
        result = client.post("/api/finance/simulate", json={
            "amount_tnd": 80000,
            "duration_months": 180.5,
            "annual_nominal_rate_pct": 9,
        })

        self.assertEqual(result.status_code, 422)

    def test_negative_amount(self):
        result = client.post("/api/finance/simulate", json={
            "amount_tnd": -1000,
            "duration_months": 180,
            "annual_nominal_rate_pct": 9,
        })

        self.assertEqual(result.status_code, 422)

    def test_boolean_amount(self):
        result = client.post("/api/finance/simulate", json={
            "amount_tnd": True,
            "duration_months": 180,
            "annual_nominal_rate_pct": 9,
        })

        self.assertEqual(result.status_code, 422)

    def test_debt_capacity(self):
        result = client.post("/api/finance/debt-capacity", json={
            "monthly_income_tnd": 2500,
            "existing_monthly_debt_tnd": 200,
            "max_debt_ratio": 0.4,
        })

        self.assertEqual(result.status_code, 200)

        self.assertEqual(
            result.json()["data"]["max_monthly_payment_tnd"],
            800,
        )

    def test_no_capacity(self):
        result = client.post("/api/finance/debt-capacity", json={
            "monthly_income_tnd": 2500,
            "existing_monthly_debt_tnd": 1200,
            "max_debt_ratio": 0.4,
        })

        self.assertEqual(result.status_code, 200)

        self.assertEqual(
            result.json()["data"]["max_monthly_payment_tnd"],
            0,
        )

    def test_invalid_ratio(self):
        result = client.post("/api/finance/debt-capacity", json={
            "monthly_income_tnd": 2500,
            "existing_monthly_debt_tnd": 200,
            "max_debt_ratio": 40,
        })

        self.assertEqual(result.status_code, 422)


if __name__ == "__main__":
    unittest.main()
