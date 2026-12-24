"""Tests du catalogue bancaire et de la recherche documentaire."""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.server import app


client = TestClient(app)


class TestCatalogAPI(unittest.TestCase):

    def test_catalog_counts(self):
        response = client.get("/api/catalog")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["bank"], "BH Bank")
        self.assertEqual(len(data["credit_rates"]), 4)
        self.assertEqual(len(data["savings_plans"]), 27)

    def test_synthetic_rates_preserved(self):
        data = client.get("/api/catalog").json()

        for rate in data["credit_rates"]:
            self.assertEqual(
                rate["is_synthetic"].lower(),
                "true",
            )

            self.assertEqual(
                rate["product_id"],
                "HOME_DIRECT",
            )

    def test_savings_provenance(self):
        data = client.get("/api/catalog").json()

        for plan in data["savings_plans"]:
            self.assertEqual(plan["source_id"], "SRC002")
            self.assertEqual(
                plan["is_synthetic"].lower(),
                "false",
            )

    def test_manifest_contains_sources(self):
        data = client.get("/api/catalog").json()

        source_ids = {
            row["source_id"]
            for row in data["sources"]
        }

        self.assertTrue({
            "SRC001",
            "SRC002",
            "SRC005",
            "SYN001",
        }.issubset(source_ids))

    def test_empty_document_query(self):
        response = client.post(
            "/api/documents/search",
            json={"query": "   "},
        )

        self.assertEqual(response.status_code, 422)

    @patch("api.catalog.search_credit_documents")
    def test_exact_reference_forwarding(self, search):
        search.return_value = {
            "status": "ok",
            "data": {"passages": []},
            "sources": [],
            "message": "Test",
        }

        response = client.post(
            "/api/documents/search",
            json={
                "query": "Duree maximale",
                "exact_reference": "Le Credit Direct",
            },
        )

        self.assertEqual(response.status_code, 200)

        search.assert_called_once_with(
            query="Duree maximale",
            exact_reference="Le Credit Direct",
        )

    def test_real_document_search(self):
        response = client.post(
            "/api/documents/search",
            json={
                "query": "Duree maximale du Credit Direct",
                "exact_reference": "Le Credit Direct",
            },
        )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(result["status"], "ok")
        self.assertTrue(result["data"]["passages"])

        source_ids = {
            passage["source_id"]
            for passage in result["data"]["passages"]
        }

        self.assertIn("SRC001", source_ids)


if __name__ == "__main__":
    unittest.main()
