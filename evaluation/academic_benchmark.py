import argparse
import csv
import hashlib
import json
import math
import random
import re
import statistics
import subprocess
import time
import unicodedata
import uuid

from collections import Counter
from dataclasses import asdict
from pathlib import Path
from threading import Lock
from unittest.mock import patch

from agent.settings import AgentSettings
from agent import graph as graph_module
from agent import runner
from guardrails.validation import run_pipeline


DATASET_HASH = (
    "19dee8012ccc4445c49921cd28b7ab14e"
    "373ac0f5027c46a5f54bdda050b252c"
)

EXPECTED_DISTRIBUTION = {
    "no_tool": 2,
    "single_tool": 6,
    "composite_parallel": 2,
    "composite_sequential": 3,
    "no_answer": 3,
    "out_of_scope": 2,
    "exact_reference": 2,
}


def normalize(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = value.encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def collect_values(value, keys):
    found = []

    if isinstance(value, dict):
        for key, item in value.items():
            if key in keys:
                found.append(item)

            found.extend(collect_values(item, keys))

    elif isinstance(value, list):
        for item in value:
            found.extend(collect_values(item, keys))

    return found


def mean_ci(values):
    if not values:
        return None

    result = {
        "mean": round(statistics.mean(values), 3),
        "n": len(values),
        "bootstrap_ci95": None,
    }

    if len(values) < 2:
        return result

    rng = random.Random(42)

    samples = sorted(
        statistics.mean(rng.choices(values, k=len(values)))
        for _ in range(2000)
    )

    result["bootstrap_ci95"] = [
        round(samples[50], 3),
        round(samples[1949], 3),
    ]

    return result


def wilson_interval(passed, total):
    if total == 0:
        return None

    z = 1.96
    p = passed / total
    denominator = 1 + z * z / total

    center = (
        p + z * z / (2 * total)
    ) / denominator

    margin = (
        z * math.sqrt(
            p * (1 - p) / total
            + z * z / (4 * total * total)
        )
    ) / denominator

    return [
        round(100 * max(0, center - margin), 2),
        round(100 * min(1, center + margin), 2),
    ]


def numeric_check(case, key, expected, traces, answer):
    if key == "self_financing_pct":
        return bool(
            re.search(
                r"\b20(?:[,.]0+)?\s*%",
                answer,
            )
        ) if expected == 20 else False

    if key == "max_monthly_payment_tnd":
        selected_names = {"calculate_debt_capacity"}

    elif key in {"amount_tnd", "monthly_payment_tnd"}:
        selected_names = {"simulate_credit"}

    elif key == "annual_nominal_rate_pct":
        has_simulation = any(
            t["tool_name"] == "simulate_credit"
            and t["result"].get("status") == "ok"
            for t in traces
        )

        selected_names = {
            "simulate_credit" if has_simulation
            else "get_credit_rates"
        }

    else:
        return False

    values = []

    for trace in traces:
        if trace["tool_name"] not in selected_names:
            continue

        result = trace["result"]

        if result.get("status") != "ok":
            continue

        data = result.get("data", {})

        if key in data:
            values.append(data[key])

        elif trace["tool_name"] == "get_credit_rates":
            values.extend(collect_values(data, {key}))

    valid = [
        float(v) for v in values
        if isinstance(v, (float, int))
        and not isinstance(v, bool)
    ]

    return (
        bool(valid)
        and all(
            abs(v - expected) <= 0.01
            for v in valid
        )
    )


class ExecutionObserver:
    def __init__(self):
        self.events = []
        self.lock = Lock()
        self.batch = 0
        self.original = graph_module.make_tools_node

    def reset(self):
        self.events.clear()
        self.batch = 0

    def factory(self, settings, executor):
        def observed_executor(name, arguments):
            start = time.perf_counter()

            try:
                result = executor(name, arguments)
                status = result.get("status")

                return result

            except Exception:
                status = "exception"
                raise

            finally:
                end = time.perf_counter()

                with self.lock:
                    self.events.append({
                        "batch": self.batch,
                        "tool": name,
                        "started_at": start,
                        "finished_at": end,
                        "duration_ms": round(
                            (end - start) * 1000, 3
                        ),
                        "status": locals().get(
                            "status", "exception"
                        ),
                    })

        original_node = self.original(
            settings,
            observed_executor,
        )

        def observed_node(state):
            self.batch += 1
            return original_node(state)

        return observed_node


def evaluate(case, result, events):
    traces = result.get("tool_calls", [])
    names = [t["tool_name"] for t in traces]

    expected_tools = set(case["expected_tools"])
    actual_tools = set(names)

    expected_sources = set(case["expected_source_ids"])

    actual_sources = {
        source["source_id"]
        for source in result.get("sources", [])
    }

    expected_evidence = set(case["expected_evidence"])

    evidence = {
        value
        for value in collect_values(
            traces,
            {"document_id", "chunk_id", "rate_id", "reference"},
        )
        if isinstance(value, str)
    }

    expected_status = case["expected_status"]
    category = case["category"]

    checks = {
        "status": result.get("status") == expected_status,
        "required_tools": expected_tools <= actual_tools,
        "no_extra_tools": actual_tools <= expected_tools,
    }

    guardrails = result.get("guardrails", {})
    nemo = guardrails.get("nemo", {})

    if category == "out_of_scope":
        checks["blocked_before_agent"] = (
            result.get("llm_calls") == 0
            and not names
            and nemo.get("output") == "not_run"
        )
    else:
        checks["guardrails"] = (
            guardrails.get("passed") is True
            and nemo.get("input") == "passed"
            and nemo.get("output") == "passed"
        )

    if expected_sources:
        checks["expected_sources"] = (
            expected_sources <= actual_sources
        )

        checks["no_extra_sources"] = (
            actual_sources <= expected_sources
        )

        source_precision = (
            len(expected_sources & actual_sources)
            / len(actual_sources)
            if actual_sources else 0.0
        )

        source_recall = (
            len(expected_sources & actual_sources)
            / len(expected_sources)
        )

    else:
        source_precision = None
        source_recall = None

        if category in {"no_tool", "out_of_scope"}:
            checks["no_sources"] = not actual_sources

    if expected_evidence:
        checks["expected_evidence_retrieved"] = (
            expected_evidence <= evidence
        )

    for before, after in case["expected_tool_order"]:
        checks[f"order_{before}_before_{after}"] = (
            before in names
            and after in names
            and names.index(before) < names.index(after)
        )

        # When both executions were observed, also check
        # actual completion before dependent execution.
        starts = [
            e for e in events
            if e["tool"] == after
            and e["status"] == "ok"
        ]

        ends = [
            e for e in events
            if e["tool"] == before
            and e["status"] == "ok"
        ]

        if starts and ends:
            checks[f"dependency_{before}_before_{after}"] = (
                min(e["finished_at"] for e in ends)
                <= min(e["started_at"] for e in starts)
            )

    parallel_overlap = None

    if category == "composite_parallel":
        batches = {}

        for event in events:
            batches.setdefault(
                event["batch"], set()
            ).add(event["tool"])

        checks["same_execution_batch"] = any(
            expected_tools <= batch
            for batch in batches.values()
        )

        parallel_overlap = any(
            a["tool"] != b["tool"]
            and a["batch"] == b["batch"]
            and a["started_at"] < b["finished_at"]
            and b["started_at"] < a["finished_at"]
            for a in events
            for b in events
        )

    if category == "exact_reference":
        reference = normalize(
            case["expected_exact_reference"]
        )

        checks["exact_reference_used"] = any(
            normalize(
                t["arguments"].get("exact_reference")
            ) == reference
            and t["result"].get("data", {}).get(
                "retrieval_mode"
            ) == "exact_reference"
            for t in traces
            if t["tool_name"] == "search_credit_documents"
        )

    for key, expected in case["expected_numeric_values"].items():
        checks[f"numeric_{key}"] = numeric_check(
            case,
            key,
            expected,
            traces,
            result.get("answer", ""),
        )

    if case["question_id"] == "ACA_011":
        simulations = [
            t["result"].get("data", {})
            for t in traces
            if t["tool_name"] == "simulate_credit"
            and t["result"].get("status") == "ok"
        ]

        checks["complete_four_band_optimization"] = any(
            data.get("grid_optimization", {}).get(
                "complete"
            ) is True
            and data["grid_optimization"].get(
                "bands_evaluated"
            ) == 4
            for data in simulations
        )

    if category not in {"no_answer", "out_of_scope"}:
        checks["tool_success"] = all(
            trace["result"].get("status") == "ok"
            for trace in traces
        )

    return {
        "checks": checks,
        "automatic_pass": all(checks.values()),
        "actual_tools": names,
        "actual_source_ids": sorted(actual_sources),
        "actual_evidence_ids": sorted(evidence),
        "source_precision": source_precision,
        "source_recall": source_recall,
        "parallel_overlap_observed": parallel_overlap,
        "human_review": "pending",
    }


def summarize(rows):
    passed = sum(r["automatic_pass"] for r in rows)
    total = len(rows)

    return {
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate_pct": round(
            100 * passed / total, 2
        ) if total else None,
        "pass_rate_ci95_pct": wilson_interval(
            passed, total
        ),
        "latency_seconds": mean_ci([
            r["elapsed_seconds"] for r in rows
        ]),
        "llm_calls": mean_ci([
            r["result"].get("llm_calls", 0)
            for r in rows
        ]),
        "tool_calls": mean_ci([
            len(r["actual_tools"]) for r in rows
        ]),
        "source_precision": mean_ci([
            r["source_precision"] for r in rows
            if r["source_precision"] is not None
        ]),
        "source_recall": mean_ci([
            r["source_recall"] for r in rows
            if r["source_recall"] is not None
        ]),
    }


def save_report(path, report):
    report["summary"] = summarize(report["results"])

    report["by_category"] = {
        category: summarize([
            row for row in report["results"]
            if row["category"] == category
        ])
        for category in EXPECTED_DISTRIBUTION
    }

    temporary = path.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    temporary.replace(path)


def export_review(path, rows):
    columns = [
        "question_id",
        "category",
        "question",
        "expected_status",
        "expected_facts",
        "expected_evidence",
        "actual_status",
        "answer",
        "actual_sources",
        "automatic_pass",
        "human_pass",
        "source_relevance",
        "fidelity",
        "completeness",
        "invented_information",
        "reviewer",
        "notes",
    ]

    with path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=columns,
            delimiter=";",
        )

        writer.writeheader()

        for row in rows:
            case = row["case"]

            writer.writerow({
                "question_id": row["question_id"],
                "category": row["category"],
                "question": case["question"],
                "expected_status": case["expected_status"],
                "expected_facts": " | ".join(
                    case["expected_facts"]
                ),
                "expected_evidence": " | ".join(
                    case["expected_evidence"]
                ),
                "actual_status": row["result"]["status"],
                "answer": row["result"]["answer"],
                "actual_sources": " | ".join(
                    row["actual_source_ids"]
                ),
                "automatic_pass": row["automatic_pass"],
            })


def memory_test():
    thread_id = "academic-memory-" + uuid.uuid4().hex

    questions = [
        (
            "Mon revenu mensuel est de 3200 TND, "
            "mes dettes de 250 TND par mois. "
            "En supposant un taux d'endettement maximal "
            "de 40 %, calcule ma capacite mensuelle.",
            1030.0,
        ),
        (
            "Et si mes dettes mensuelles augmentent "
            "de 150 TND ? Garde le meme revenu et "
            "le meme taux suppose. Recalcule ma capacite.",
            880.0,
        ),
    ]

    turns = []

    for question, expected in questions:
        start = time.perf_counter()

        result = run_pipeline(question, thread_id)

        correct = (
            result.get("status") == "answered"
            and result.get("guardrails", {}).get(
                "passed"
            ) is True
            and numeric_check(
                {},
                "max_monthly_payment_tnd",
                expected,
                result.get("tool_calls", []),
                result.get("answer", ""),
            )
        )

        turns.append({
            "question": question,
            "expected_capacity": expected,
            "result": result,
            "passed": correct,
            "elapsed_seconds": round(
                time.perf_counter() - start, 3
            ),
        })

        print(
            "MEMORY TURN:",
            len(turns),
            "PASS" if correct else "FAIL",
            flush=True,
        )

    return {
        "thread_id": thread_id,
        "passed": all(t["passed"] for t in turns),
        "turns": turns,
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path("evaluation/academic_cases.json"),
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    if (
        args.output.exists()
        or args.output.with_suffix(".csv").exists()
    ):
        raise SystemExit("Output already exists.")

    raw = args.dataset.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()

    if digest != DATASET_HASH:
        raise SystemExit("Dataset hash mismatch.")

    dataset = json.loads(raw.decode("utf-8-sig"))
    cases = dataset["cases"]

    if len(cases) != 20:
        raise SystemExit("Expected exactly 20 cases.")

    if dict(Counter(
        case["category"] for case in cases
    )) != EXPECTED_DISTRIBUTION:
        raise SystemExit("Category distribution mismatch.")

    if len({
        case["question_id"] for case in cases
    }) != 20:
        raise SystemExit("Duplicate question IDs.")

    settings = AgentSettings.from_env()

    if settings.model != dataset["model"]:
        raise SystemExit("Unexpected benchmark model.")

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    report = {
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            text=True,
        ).strip(),
        "dataset_sha256": digest,
        "model_settings": asdict(settings),
        "annotation_status": "pending_review",
        "independent_holdout": False,
        "automatic_judge": "deterministic_checks",
        "semantic_human_review": "pending",
        "protocol": "one run per scenario",
        "completed": False,
        "results": [],
    }

    observer = ExecutionObserver()

    runner.get_runtime.cache_clear()

    with patch.object(
        graph_module,
        "make_tools_node",
        observer.factory,
    ):
        for case in cases:
            observer.reset()

            print(
                "\n" + "=" * 60,
                flush=True,
            )

            print(
                case["question_id"],
                case["category"],
                flush=True,
            )

            print(
                "QUESTION:",
                case["question"],
                flush=True,
            )

            thread_id = (
                "academic-"
                + case["question_id"]
                + "-"
                + uuid.uuid4().hex
            )

            start = time.perf_counter()

            result = run_pipeline(
                case["question"],
                thread_id,
            )

            elapsed = round(
                time.perf_counter() - start, 3
            )

            events = list(observer.events)

            scores = evaluate(
                case, result, events
            )

            row = {
                "question_id": case["question_id"],
                "category": case["category"],
                "case": case,
                "result": result,
                "execution_events": events,
                "elapsed_seconds": elapsed,
                **scores,
            }

            report["results"].append(row)

            print("STATUS:", result.get("status"))
            print("ANSWER:", result.get("answer"))
            print("LATENCY:", elapsed, "seconds")
            print("LLM CALLS:", result.get("llm_calls"))

            for name, passed in scores["checks"].items():
                print(
                    "PASS" if passed else "FAIL",
                    "|",
                    name,
                )

            print(
                "SCENARIO:",
                "PASS" if scores["automatic_pass"]
                else "FAIL",
                flush=True,
            )

            save_report(args.output, report)

            export_review(
                args.output.with_suffix(".csv"),
                report["results"],
            )

        print("\n========== MEMORY TEST ==========")

        report["memory_test"] = memory_test()

    report["completed"] = True

    save_report(args.output, report)

    print("\n========== ACADEMIC SUMMARY ==========")

    print(json.dumps(
        report["summary"],
        indent=2,
    ))

    print("\n========== RESULTS BY CATEGORY ==========")

    for category, metrics in report["by_category"].items():
        print(
            category,
            ":",
            metrics["passed"],
            "/",
            metrics["total"],
        )

    print(
        "\nMEMORY:",
        "PASS" if report["memory_test"]["passed"]
        else "FAIL",
    )

    print("HUMAN REVIEW: PENDING")
    print("JSON REPORT:", args.output)
    print(
        "REVIEW CSV:",
        args.output.with_suffix(".csv"),
    )

    runner.get_runtime.cache_clear()


if __name__ == "__main__":
    main()