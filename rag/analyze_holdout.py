import argparse
import hashlib
import json
from pathlib import Path
from itertools import combinations

import numpy as np


ROOT = Path(__file__).resolve().parents[1]

SOURCE = ROOT / "data/processed/holdout_evaluation.json"
OUTPUT = ROOT / "data/processed/holdout_analysis.json"

VERSIONS = ("V1", "V2", "V3")

METRICS = (
    "recall",
    "precision",
    "mrr",
    "hit",
    "hit_at_1",
    "evidence_coverage",
    "latency_ms",
)

SEED = 42
N_BOOTSTRAP = 10000


def bootstrap_ci(values, seed=SEED):
    values = np.asarray(values, dtype=float)

    if len(values) == 0:
        return None

    if not np.isfinite(values).all():
        raise ValueError("Non-finite metric values")

    result = {
        "n": len(values),
        "mean": float(values.mean()),
        "ci95": None,
    }

    if len(values) < 2:
        return result

    rng = np.random.default_rng(seed)

    indices = rng.integers(
        0, len(values),
        size=(N_BOOTSTRAP, len(values)),
    )

    means = values[indices].mean(axis=1)

    lower, upper = np.percentile(
        means, [2.5, 97.5]
    )

    result["ci95"] = [
        float(lower),
        float(upper),
    ]

    return result


def index_results(rows):
    indexed = {}

    for row in rows:
        qid = row["question_id"]
        version = row["configuration"]

        if version not in VERSIONS:
            raise ValueError(f"Unknown version: {version}")

        group = indexed.setdefault(qid, {})

        if version in group:
            raise ValueError(
                f"Duplicate result: {qid}/{version}"
            )

        group[version] = row

    for qid, group in indexed.items():
        if set(group) != set(VERSIONS):
            raise ValueError(
                f"Incomplete comparison: {qid}"
            )

        reference = group["V1"]

        for row in group.values():
            for field in (
                "category",
                "query",
                "expected_status",
                "expected_document_ids",
                "expected_facts",
            ):
                if row[field] != reference[field]:
                    raise ValueError(
                        f"Inconsistent annotation: {qid}/{field}"
                    )

            positive = row["expected_status"] == "ok"

            if positive != (row["metrics"] is not None):
                raise ValueError(
                    f"Inconsistent metrics: {qid}"
                )

    return indexed


def metric_value(row, metric):
    if metric == "latency_ms":
        value = float(row["latency_ms"])
        if not np.isfinite(value) or value < 0:
            raise ValueError("Invalid latency")
        return value

    if row["metrics"] is None:
        return None

    value = float(row["metrics"][metric])

    if not np.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"Invalid metric: {metric}")

    return value


def compare(indexed, metric):
    question_ids = sorted(indexed)

    eligible = [
        qid for qid in question_ids
        if metric_value(
            indexed[qid]["V1"], metric
        ) is not None
    ]

    values = {
        version: np.asarray([
            metric_value(
                indexed[qid][version], metric
            )
            for qid in eligible
        ], dtype=float)
        for version in VERSIONS
    }

    summaries = {
        version: bootstrap_ci(values[version])
        for version in VERSIONS
    }

    comparisons = {}

    for before, after in combinations(VERSIONS, 2):
        delta = values[after] - values[before]

        # Paired bootstrap: resample question-level differences.
        stats = bootstrap_ci(delta)

        comparisons[f"{after}_minus_{before}"] = {
            "delta": stats,
            "improved": int(np.sum(
                delta < -1e-9
                if metric == "latency_ms"
                else delta > 1e-9
            )),
            "regressed": int(np.sum(
                delta > 1e-9
                if metric == "latency_ms"
                else delta < -1e-9
            )),
            "unchanged": int(np.sum(
                np.abs(delta) <= 1e-9
            )),
            "per_question_delta": {
                qid: float(d)
                for qid, d in zip(eligible, delta)
            },
        }

    return {
        "configurations": summaries,
        "paired_comparisons": comparisons,
    }


def analyze(report):
    indexed = index_results(
        report["semantic_results"]
    )

    exact = report["exact_results"]
    exact_ids = [row["question_id"] for row in exact]

    if len(exact_ids) != len(set(exact_ids)):
        raise ValueError("Duplicate exact questions")

    if set(exact_ids) & set(indexed):
        raise ValueError("Semantic/exact overlap")

    if len(indexed) + len(exact_ids) != report["question_count"]:
        raise ValueError("Inconsistent question count")

    categories = sorted({
        group["V1"]["category"]
        for group in indexed.values()
    })

    return {
        "dataset_sha256": report["dataset_sha256"],
        "question_count": report["question_count"],
        "configurations": report["configurations"],
        "method": {
            "bootstrap_samples": N_BOOTSTRAP,
            "confidence_level": 0.95,
            "seed": SEED,
            "paired": True,
        },
        "overall": {
            metric: compare(indexed, metric)
            for metric in METRICS
        },
        "by_category": {
            category: {
                metric: compare({
                    qid: group
                    for qid, group in indexed.items()
                    if group["V1"]["category"] == category
                }, metric)
                for metric in METRICS
            }
            for category in categories
        },
        "exact_reference": {
            "count": len(exact),
            "accuracy": report["exact_reference_accuracy"],
        },
        "limitations": [
            "Exploratory analysis on a small holdout.",
            "Retrieval metrics exclude negative questions.",
            "Latency includes all semantic questions.",
            "Negative answerability requires human review.",
            "Exact references are evaluated separately.",
            "Latency is based on one measurement per configuration and question.",
            "Intervals are not adjusted for multiple comparisons.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--input", type=Path, default=SOURCE
    )

    parser.add_argument(
        "--output", type=Path, default=OUTPUT
    )

    args = parser.parse_args()

    if not args.input.exists():
        raise SystemExit(
            f"HOLDOUT RESULTS NOT AVAILABLE: {args.input}"
        )

    raw = args.input.read_bytes()
    report = json.loads(raw)

    result = analyze(report)

    result["evaluation_sha256"] = (
        hashlib.sha256(raw).hexdigest()
    )

    args.output.parent.mkdir(
        parents=True, exist_ok=True
    )

    args.output.write_text(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    print("HOLDOUT ANALYSIS: OK")

    for metric, data in result["overall"].items():
        print(f"\n{metric.upper()}")

        for version, stats in data["configurations"].items():
            print(version, stats)

    print("\nRESULTS SAVED:", args.output)


if __name__ == "__main__":
    main()
