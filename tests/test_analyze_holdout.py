import unittest
from copy import deepcopy

from rag.analyze_holdout import (
    bootstrap_ci,
    index_results,
    metric_value,
    compare,
    analyze,
    VERSIONS,
)


def make_report():
    rows = []

    for i in range(3):
        for version, score, latency in (
            ("V1", 0.5, 800),
            ("V2", 0.75, 400),
            ("V3", 1.0, 500),
        ):
            positive = i != 2

            rows.append({
                "question_id": f"TEST_{i}",
                "configuration": version,
                "category": (
                    "simple" if positive else "no_answer"
                ),
                "query": f"Question fictive {i}",
                "expected_status": (
                    "ok" if positive else "not_found"
                ),
                "expected_document_ids": (
                    ["DOC_TEST"] if positive else []
                ),
                "expected_facts": (
                    ["Fait fictif"] if positive else []
                ),
                "latency_ms": latency,
                "metrics": {
                    "recall": score,
                    "precision": score,
                    "mrr": score,
                    "hit": 1.0,
                    "hit_at_1": score,
                    "evidence_coverage": score,
                } if positive else None,
            })

    return {
        "dataset_sha256": "synthetic_test",
        "question_count": 3,
        "configurations": {
            version: {} for version in VERSIONS
        },
        "semantic_results": rows,
        "exact_results": [],
        "exact_reference_accuracy": None,
    }


class TestBootstrap(unittest.TestCase):

    def test_empty(self):
        self.assertIsNone(bootstrap_ci([]))

    def test_single_value(self):
        result = bootstrap_ci([0.8])
        self.assertEqual(result["n"], 1)
        self.assertAlmostEqual(result["mean"], 0.8)
        self.assertIsNone(result["ci95"])

    def test_constant_values(self):
        result = bootstrap_ci([0.5] * 10)
        self.assertEqual(result["ci95"], [0.5, 0.5])

    def test_reproducibility(self):
        values = [0.2, 0.4, 0.6, 0.8]
        self.assertEqual(
            bootstrap_ci(values),
            bootstrap_ci(values),
        )

    def test_invalid_values(self):
        with self.assertRaises(ValueError):
            bootstrap_ci([float("nan"), 0.5])

    def test_known_mean(self):
        result = bootstrap_ci([0.0, 0.5, 1.0])
        self.assertAlmostEqual(result["mean"], 0.5)


class TestPairing(unittest.TestCase):

    def test_complete_pairing(self):
        report = make_report()
        indexed = index_results(
            report["semantic_results"]
        )
        self.assertEqual(len(indexed), 3)

    def test_missing_configuration(self):
        rows = make_report()["semantic_results"]
        with self.assertRaises(ValueError):
            index_results(rows[:-1])

    def test_duplicate_result(self):
        rows = make_report()["semantic_results"]
        rows.append(deepcopy(rows[0]))
        with self.assertRaises(ValueError):
            index_results(rows)

    def test_inconsistent_annotation(self):
        rows = make_report()["semantic_results"]
        rows[1]["query"] = "Different question"
        with self.assertRaises(ValueError):
            index_results(rows)

    def test_unknown_configuration(self):
        rows = make_report()["semantic_results"]
        rows[0]["configuration"] = "V4"
        with self.assertRaises(ValueError):
            index_results(rows)

    def test_inconsistent_metrics(self):
        rows = make_report()["semantic_results"]
        rows[0]["metrics"] = None
        with self.assertRaises(ValueError):
            index_results(rows)


class TestMetrics(unittest.TestCase):

    def setUp(self):
        self.report = make_report()
        self.indexed = index_results(
            self.report["semantic_results"]
        )

    def test_negative_excluded(self):
        result = compare(self.indexed, "recall")
        self.assertEqual(
            result["configurations"]["V1"]["n"], 2
        )

    def test_latency_includes_negative(self):
        result = compare(self.indexed, "latency_ms")
        self.assertEqual(
            result["configurations"]["V1"]["n"], 3
        )

    def test_paired_delta(self):
        result = compare(self.indexed, "recall")
        delta = result["paired_comparisons"][
            "V3_minus_V1"
        ]
        self.assertAlmostEqual(
            delta["delta"]["mean"], 0.5
        )
        self.assertEqual(delta["improved"], 2)
        self.assertEqual(delta["regressed"], 0)
        self.assertEqual(
            delta["delta"]["ci95"], [0.5, 0.5]
        )

    def test_latency_improvement_direction(self):
        result = compare(self.indexed, "latency_ms")
        delta = result["paired_comparisons"][
            "V2_minus_V1"
        ]
        self.assertAlmostEqual(
            delta["delta"]["mean"], -400
        )
        self.assertEqual(delta["improved"], 3)

    def test_latency_regression_direction(self):
        result = compare(self.indexed, "latency_ms")
        delta = result["paired_comparisons"][
            "V3_minus_V2"
        ]
        self.assertEqual(delta["regressed"], 3)

    def test_invalid_metric(self):
        row = deepcopy(
            self.report["semantic_results"][0]
        )
        row["metrics"]["recall"] = 1.5
        with self.assertRaises(ValueError):
            metric_value(row, "recall")

    def test_invalid_latency(self):
        row = deepcopy(
            self.report["semantic_results"][0]
        )
        row["latency_ms"] = -10
        with self.assertRaises(ValueError):
            metric_value(row, "latency_ms")

    def test_unchanged_results(self):
        result = compare(self.indexed, "hit")
        delta = result["paired_comparisons"][
            "V3_minus_V1"
        ]
        self.assertEqual(delta["unchanged"], 2)


class TestAnalysis(unittest.TestCase):

    def test_full_analysis(self):
        result = analyze(make_report())
        self.assertEqual(result["question_count"], 3)
        self.assertTrue(result["method"]["paired"])
        self.assertEqual(
            result["method"]["bootstrap_samples"], 10000
        )

    def test_category_analysis(self):
        result = analyze(make_report())
        self.assertIn("simple", result["by_category"])
        self.assertIn("no_answer", result["by_category"])

    def test_negative_category(self):
        result = analyze(make_report())
        negative = result["by_category"]["no_answer"]
        self.assertIsNone(
            negative["recall"]["configurations"]["V1"]
        )

    def test_exact_reference_separation(self):
        report = make_report()
        report["exact_results"] = [{
            "question_id": "EXACT_1",
            "exact_correct": True,
        }]
        report["question_count"] = 4
        report["exact_reference_accuracy"] = 1.0

        result = analyze(report)

        self.assertEqual(
            result["exact_reference"]["count"], 1
        )
        self.assertEqual(
            result["exact_reference"]["accuracy"], 1.0
        )

    def test_invalid_question_count(self):
        report = make_report()
        report["question_count"] = 10
        with self.assertRaises(ValueError):
            analyze(report)

    def test_exact_semantic_overlap(self):
        report = make_report()
        report["exact_results"] = [{
            "question_id": "TEST_0",
            "exact_correct": True,
        }]
        report["question_count"] = 4

        with self.assertRaises(ValueError):
            analyze(report)


if __name__ == "__main__":
    unittest.main()
