
import unittest
from copy import deepcopy
from unittest.mock import Mock, patch

from rag.evaluate_holdout import (
    normalize_query,
    validate_holdout,
    retrieve,
    summarize,
)


def make_rows():
    return [
        {
            "question_id": f"TEST_{i:03d}",
            "category": "simple",
            "query": f"Question technique fictive {i}",
            "exact_reference": None,
            "expected_status": "ok",
            "expected_document_ids": ["DOC_TEST"],
            "expected_facts": ["Fait fictif"],
            "evidence_groups": [["DOC_TEST"]],
        }
        for i in range(20)
    ]


class TestHoldoutValidation(unittest.TestCase):

    def test_normalization(self):
        self.assertEqual(
            normalize_query("CRÉDIT Direct ?"),
            "credit direct",
        )

    def test_valid_dataset(self):
        self.assertTrue(
            validate_holdout(make_rows(), [])
        )

    def test_invalid_question_count(self):
        with self.assertRaises(ValueError):
            validate_holdout(make_rows()[:19], [])

    def test_duplicate_id(self):
        rows = make_rows()
        rows[1]["question_id"] = rows[0]["question_id"]

        with self.assertRaises(ValueError):
            validate_holdout(rows, [])

    def test_duplicate_query(self):
        rows = make_rows()
        rows[1]["query"] = rows[0]["query"].upper()

        with self.assertRaises(ValueError):
            validate_holdout(rows, [])

    def test_development_overlap(self):
        rows = make_rows()
        development = [
            {"query": rows[0]["query"]}
        ]

        with self.assertRaises(ValueError):
            validate_holdout(rows, development)

    def test_missing_field(self):
        rows = make_rows()
        del rows[0]["expected_facts"]

        with self.assertRaises(ValueError):
            validate_holdout(rows, [])

    def test_missing_positive_evidence(self):
        rows = make_rows()
        rows[0]["expected_document_ids"] = []

        with self.assertRaises(ValueError):
            validate_holdout(rows, [])

    def test_invalid_evidence_group(self):
        rows = make_rows()
        rows[0]["evidence_groups"] = [["UNKNOWN"]]

        with self.assertRaises(ValueError):
            validate_holdout(rows, [])

    def test_invalid_status(self):
        rows = make_rows()
        rows[0]["expected_status"] = "invalid"

        with self.assertRaises(ValueError):
            validate_holdout(rows, [])

    def test_valid_negative_question(self):
        rows = make_rows()
        rows[0].update({
            "expected_status": "not_found",
            "expected_document_ids": [],
            "expected_facts": [],
            "evidence_groups": [],
        })

        self.assertTrue(
            validate_holdout(rows, [])
        )

    def test_negative_with_evidence(self):
        rows = make_rows()
        rows[0]["expected_status"] = "not_found"

        with self.assertRaises(ValueError):
            validate_holdout(rows, [])


class TestFrozenConfigurations(unittest.TestCase):

    @patch("rag.evaluate_holdout.rerank")
    def test_v1_configuration(self, reranker):
        baseline = Mock()
        enriched = Mock()

        retrieve("V1", "test", baseline, enriched)

        baseline.search.assert_called_once_with(
            "test", top_k=20
        )

        reranker.assert_called_once_with(
            "test",
            baseline.search.return_value,
            top_n=4,
        )

        enriched.search.assert_not_called()

    @patch("rag.evaluate_holdout.rerank")
    def test_v2_configuration(self, reranker):
        baseline = Mock()
        enriched = Mock()

        retrieve("V2", "test", baseline, enriched)

        enriched.search.assert_called_once_with(
            "test", top_k=10
        )

        reranker.assert_called_once_with(
            "test",
            enriched.search.return_value,
            top_n=4,
        )

        baseline.search.assert_not_called()

    @patch("rag.evaluate_holdout.composite_search")
    def test_v3_configuration(self, composite):
        baseline = Mock()
        enriched = Mock()

        retrieve("V3", "test", baseline, enriched)

        composite.assert_called_once_with(
            enriched,
            "test",
            top_k=10,
            top_n=4,
        )

    def test_unknown_configuration(self):
        with self.assertRaises(ValueError):
            retrieve("V4", "test", Mock(), Mock())


class TestHoldoutSummary(unittest.TestCase):

    def test_empty_results(self):
        result = summarize([])

        for version in ("V1", "V2", "V3"):
            self.assertEqual(
                result[version]["semantic_questions"], 0
            )
            self.assertIsNone(
                result[version]["recall"]
            )

    def test_negative_excluded_from_metrics(self):
        positive = {
            "configuration": "V1",
            "latency_ms": 100,
            "metrics": {
                "recall": 1.0,
                "precision": 0.5,
                "mrr": 1.0,
                "hit": True,
                "hit_at_1": True,
                "evidence_coverage": 1.0,
            },
        }

        negative = {
            "configuration": "V1",
            "latency_ms": 200,
            "metrics": None,
        }

        result = summarize(
            [positive, negative]
        )["V1"]

        self.assertEqual(result["recall"], 1.0)
        self.assertEqual(result["positive_questions"], 1)
        self.assertEqual(result["negative_questions"], 1)
        self.assertEqual(result["latency_ms"], 150)


if __name__ == "__main__":
    unittest.main()
