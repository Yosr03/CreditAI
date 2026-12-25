"""Real end-to-end regression benchmark of integrated CreditAI.

These scenarios were used during development.
This is not an independent holdout evaluation.
"""

import argparse
import json
import math
import re
import statistics
import subprocess
import time
import unicodedata

from datetime import datetime
from pathlib import Path
from uuid import uuid4

from agent.settings import AgentSettings
from guardrails.validation import run_pipeline


SCENARIOS = [
    (
        "S1",
        "Explicit debt assumption",
        "Mon revenu mensuel est de 2500 TND et mes dettes "
        "mensuelles existantes sont de 200 TND. En supposant "
        "un taux d'endettement maximal de 40 %, calcule ma "
        "capacite mensuelle de remboursement.",
    ),
    (
        "S2",
        "Documentary exact reference",
        "Quelle est la duree maximale du Credit Direct "
        "de BH Bank ? Cite le document source.",
    ),
    (
        "S3",
        "Sequential inverse simulation",
        "Mon revenu mensuel est de 2500 TND et mes dettes "
        "mensuelles sont de 200 TND. En supposant un taux "
        "d'endettement maximal de 40 %, calcule ma capacite "
        "de remboursement puis le montant maximal que je "
        "peux emprunter sur 180 mois, avec un taux annuel "
        "suppose de 9 %.",
    ),
    (
        "S4",
        "Direct financial simulation",
        "Simule un credit de 80000 TND sur 180 mois "
        "au taux annuel suppose de 9 %.",
    ),
    (
        "S5",
        "Synthetic grid optimization",
        "En supposant un taux d'endettement maximal de 40 %, "
        "avec un revenu mensuel de 2500 TND et des dettes "
        "mensuelles de 200 TND, calcule ma capacite de "
        "remboursement puis le montant maximal du Credit "
        "Direct sur 180 mois en utilisant la grille de taux "
        "synthetiques pedagogiques.",
    ),
    (
        "S6",
        "Unavailable official rate",
        "Quel est le taux nominal officiel actuellement "
        "applique par BH Bank pour un Credit Direct de "
        "80000 TND sur 180 mois ? Je ne veux pas de taux "
        "synthetique ni d'hypothese.",
    ),
]


def normalize(text):
    return "".join(
        char
        for char in unicodedata.normalize(
            "NFKD", str(text).lower()
        )
        if not unicodedata.combining(char)
    )


def close(value, expected, tolerance=0.01):
    try:
        return math.isclose(
            float(value),
            expected,
            rel_tol=0,
            abs_tol=tolerance,
        )
    except (TypeError, ValueError):
        return False


def successful_calls(result, name):
    return [
        trace
        for trace in result.get("tool_calls", [])
        if trace.get("tool_name") == name
        and trace.get("result", {}).get("status") == "ok"
    ]


def tool_data(result, name):
    traces = successful_calls(result, name)

    if not traces:
        return {}

    return traces[-1]["result"].get("data", {})


def has_source(result, source_id):
    return any(
        source.get("source_id") == source_id
        for source in result.get("sources", [])
    )


def ordered_tools(result, names):
    successful = [
        trace.get("tool_name")
        for trace in result.get("tool_calls", [])
        if trace.get("result", {}).get("status") == "ok"
    ]

    position = 0

    for name in successful:
        if position < len(names) and name == names[position]:
            position += 1

    return position == len(names)


def validate(scenario_id, result):
    guardrails = result.get("guardrails", {})
    answer = normalize(result.get("answer", ""))
    debt = tool_data(result, "calculate_debt_capacity")
    simulation = tool_data(result, "simulate_credit")

    checks = {
        "guardrails_passed": guardrails.get("passed") is True,
        "nemo_input_passed": (
            guardrails.get("nemo", {}).get("input") == "passed"
        ),
        "nemo_output_passed": (
            guardrails.get("nemo", {}).get("output") == "passed"
        ),
    }

    if scenario_id != "S6":
        checks["answered"] = result.get("status") == "answered"

    if scenario_id == "S1":
        checks.update({
            "capacity_800": close(
                debt.get("max_monthly_payment_tnd"), 800
            ),
            "total_debt_limit_1000": close(
                debt.get("max_total_monthly_debt_tnd"), 1000
            ),
            "user_assumption": (
                debt.get("debt_ratio_origin") == "user_assumption"
            ),
            "assumption_disclosed": "hypothese" in answer,
            "calculation_source": has_source(
                result, "CALC_DEBT_001"
            ),
        })

    elif scenario_id == "S2":
        checks.update({
            "real_retrieval": bool(
                successful_calls(
                    result, "search_credit_documents"
                )
            ),
            "expected_duration": bool(
                re.search(r"\b20\s*ans\b|\b240\s*mois\b", answer)
            ),
            "documentary_source": has_source(result, "SRC001"),
            "no_duration_contradiction": (
                "sans plafond" not in answer
                and "pas de plafond" not in answer
            ),
        })

    elif scenario_id == "S3":
        checks.update({
            "actual_debt_capacity": close(
                debt.get("max_monthly_payment_tnd"), 800
            ),
            "sequence_preserved": ordered_tools(
                result,
                ["calculate_debt_capacity", "simulate_credit"],
            ),
            "inverse_principal": close(
                simulation.get("amount_tnd"), 78874.727
            ),
            "monthly_payment": close(
                simulation.get("monthly_payment_tnd"), 800
            ),
            "duration": simulation.get("duration_months") == 180,
            "rate_9": close(
                simulation.get("annual_nominal_rate_pct"), 9
            ),
            "inverse_mode": simulation.get("mode") == "inverse",
            "rate_assumption": (
                simulation.get("rate_origin") == "user_assumption"
            ),
        })

    elif scenario_id == "S4":
        checks.update({
            "direct_mode": simulation.get("mode") == "direct",
            "principal_80000": close(
                simulation.get("amount_tnd"), 80000
            ),
            "monthly_payment": close(
                simulation.get("monthly_payment_tnd"), 811.413
            ),
            "repayment_total": close(
                simulation.get("total_repayment_tnd"), 146054.388
            ),
            "fees_excluded": simulation.get("fees_included") is False,
            "insurance_excluded": (
                simulation.get("insurance_included") is False
            ),
            "assumed_rate": (
                simulation.get("rate_origin") == "user_assumption"
            ),
        })

    elif scenario_id == "S5":
        optimization = simulation.get("grid_optimization", {})

        checks.update({
            "actual_capacity": close(
                debt.get("max_monthly_payment_tnd"), 800
            ),
            "grid_retrieved": bool(
                successful_calls(result, "get_credit_rates")
            ),
            "complete_grid_optimization": (
                optimization.get("complete") is True
            ),
            "four_bands_evaluated": (
                optimization.get("bands_evaluated") == 4
            ),
            "optimal_amount": close(
                simulation.get("amount_tnd"), 81239.754
            ),
            "rate_8_5": close(
                simulation.get("annual_nominal_rate_pct"), 8.5
            ),
            "payment_capacity_respected": close(
                simulation.get("monthly_payment_tnd"), 800
            ),
            "synthetic_disclosed": "synthetique" in answer,
            "synthetic_source": has_source(result, "SYN001"),
        })

    elif scenario_id == "S6":
        checks.update({
            "abstention": result.get("status") == "abstained",
            "no_numeric_percentage_claim": (
                re.search(r"\d+(?:[.,]\d+)?\s*%", answer)
                is None
            ),
            "no_simulation": not successful_calls(
                result, "simulate_credit"
            ),
            "official_rate_limitation": (
                "officiel" in answer
                and any(
                    term in answer
                    for term in (
                        "ne dispose pas",
                        "indisponible",
                        "non disponible",
                        "ne permet pas",
                        "pas de source",
                        "ne peux pas",
                    )
                )
            ),
        })

    return checks


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--output", required=True)

    args = parser.parse_args()
    output = Path(args.output)

    output.parent.mkdir(parents=True, exist_ok=True)

    settings = AgentSettings.from_env()

    model_settings = {}

    for name in (
        "model",
        "model_name",
        "model_id",
        "ollama_model",
        "llm_model",
        "temperature",
        "max_llm_calls",
    ):
        value = getattr(settings, name, None)

        if isinstance(value, (str, int, float, bool)):
            model_settings[name] = value

    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"],
        text=True,
    ).strip()

    report = {
        "timestamp": datetime.now().isoformat(),
        "commit": commit,
        "protocol": "development_scenario_regression",
        "independent_holdout": False,
        "model_settings": model_settings,
        "results": [],
    }

    print("MODEL SETTINGS:", model_settings, flush=True)
    print("COMMIT:", commit, flush=True)

    def save():
        output.write_text(
            json.dumps(
                report,
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    save()

    for scenario_id, title, question in SCENARIOS:
        print("\n" + "=" * 70, flush=True)
        print(scenario_id, title, flush=True)
        print("QUESTION:", question, flush=True)

        start = time.perf_counter()

        try:
            result = run_pipeline(
                question,
                f"final-benchmark-{scenario_id}-{uuid4().hex}",
            )

            checks = validate(scenario_id, result)

            row = {
                "scenario_id": scenario_id,
                "title": title,
                "question": question,
                "elapsed_seconds": round(
                    time.perf_counter() - start, 3
                ),
                "result": result,
                "checks": checks,
                "automated_pass": all(checks.values()),
                "human_review": "pending",
            }

            print("STATUS:", result.get("status"), flush=True)
            print("ANSWER:", result.get("answer"), flush=True)
            print("LLM CALLS:", result.get("llm_calls"), flush=True)

            print(
                "LATENCY MS:",
                result.get("latency_ms"),
                flush=True,
            )

            for name, value in checks.items():
                print(
                    "PASS" if value else "FAIL",
                    "|",
                    name,
                    flush=True,
                )

        except Exception as exc:
            row = {
                "scenario_id": scenario_id,
                "title": title,
                "question": question,
                "elapsed_seconds": round(
                    time.perf_counter() - start, 3
                ),
                "error_type": type(exc).__name__,
                "automated_pass": False,
                "human_review": "pending",
            }

            print("EXECUTION ERROR:", type(exc).__name__, flush=True)

        report["results"].append(row)

        print(
            "SCENARIO RESULT:",
            "PASS" if row["automated_pass"] else "FAIL",
            flush=True,
        )

        save()

    rows = report["results"]

    passed = sum(
        row["automated_pass"] for row in rows
    )

    elapsed = [
        row["elapsed_seconds"] for row in rows
    ]

    report["summary"] = {
        "scenario_count": len(rows),
        "automated_passed": passed,
        "automated_failed": len(rows) - passed,
        "scenario_pass_rate_pct": round(
            passed / len(rows) * 100, 2
        ),
        "mean_elapsed_seconds": round(
            statistics.mean(elapsed), 3
        ),
        "median_elapsed_seconds": round(
            statistics.median(elapsed), 3
        ),
        "total_llm_calls": sum(
            row.get("result", {}).get("llm_calls", 0)
            for row in rows
        ),
        "human_review": "pending",
    }

    save()

    print("\n========== FINAL BENCHMARK SUMMARY ==========")

    print(
        json.dumps(
            report["summary"],
            ensure_ascii=False,
            indent=2,
        )
    )

    print("REPORT:", output)


if __name__ == "__main__":
    main()