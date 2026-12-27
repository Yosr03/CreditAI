import json
import math
import time

from agent.runner import run_agent
from guardrails.provenance import verify_provenance
from guardrails.input_security import question_violations, thread_violations
from guardrails.nemo_rails import check_nemo


ALLOWED_STATUSES = {
    "answered",
    "abstained",
    "needs_clarification",
    "refused",
    "error",
}

SYNTHETIC_WARNING = (
    "Attention : les outils ont utilise ou recupere des donnees "
    "synthetiques a vocation pedagogique. Les taux issus de cette "
    "grille de simulation ne sont pas des taux bancaires officiels."
)

MAX_QUESTION_LENGTH = 10000
MAX_THREAD_ID_LENGTH = 256


def input_guardrail(question, thread_id):
    violations = []

    if not isinstance(question, str):
        violations.append("invalid_question_type")
    elif not question.strip():
        violations.append("empty_question")
    elif len(question) > MAX_QUESTION_LENGTH:
        violations.append("question_too_long")
    else:
        violations.extend(question_violations(question))

    if not isinstance(thread_id, str) or not thread_id.strip():
        violations.append("invalid_thread_id")
    elif len(thread_id) > MAX_THREAD_ID_LENGTH:
        violations.append("thread_id_too_long")
    else:
        violations.extend(thread_violations(thread_id))

    invalid_thread = any(code in violations for code in (
        "invalid_thread_id", "thread_id_too_long",
        "unsafe_thread_id_characters", "credential_like_thread_id",
    ))

    return {
        "passed": not violations,
        "violations": violations,
        "question": question.strip() if isinstance(question, str) else "",
        "thread_id": "" if invalid_thread else thread_id.strip(),
    }


def _finite_nonnegative(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value) and value >= 0
    except (OverflowError, ValueError, TypeError):
        return False


def _trace_violations(trace, index):
    prefix = f"tool_call:{index}"
    if not isinstance(trace, dict):
        return [f"{prefix}:invalid_trace"]
    violations = []
    if not isinstance(trace.get("tool_name"), str) or not trace["tool_name"].strip():
        violations.append(f"{prefix}:invalid_tool_name")
    if not isinstance(trace.get("arguments"), dict):
        violations.append(f"{prefix}:invalid_arguments")
    if not _finite_nonnegative(trace.get("latency_ms")):
        violations.append(f"{prefix}:invalid_latency")
    result = trace.get("result")
    if not isinstance(result, dict):
        return violations + [f"{prefix}:invalid_result"]
    if not isinstance(result.get("status"), str) or not result["status"].strip():
        violations.append(f"{prefix}:invalid_result_status")
    if not isinstance(result.get("data"), dict):
        violations.append(f"{prefix}:invalid_result_data")
    if not isinstance(result.get("message"), str):
        violations.append(f"{prefix}:invalid_result_message")
    sources = result.get("sources")
    if not isinstance(sources, list) or any(not isinstance(item, dict) for item in sources):
        violations.append(f"{prefix}:invalid_result_sources")
    return violations


def output_guardrail(result, expected_thread_id):
    """Validate the agent response and shared source metadata."""

    violations = []

    if not isinstance(result, dict):
        return {
            "passed": False,
            "violations": ["Response must be a dictionary."],
            "result": None,
        }

    required_fields = {
        "answer", "status", "sources", "tool_calls",
        "llm_calls", "latency_ms", "thread_id",
    }

    missing = required_fields - result.keys()
    if missing:
        violations.extend(
            f"missing_field:{field}" for field in sorted(missing)
        )
        return {"passed": False, "violations": violations, "result": None}

    if not isinstance(result["answer"], str) or not result["answer"].strip():
        violations.append("Answer must be a non-empty string.")

    if not isinstance(result["status"], str) or result["status"] not in ALLOWED_STATUSES:
        violations.append("Invalid response status.")

    if not isinstance(result["sources"], list):
        violations.append("Sources must be a list.")
    else:
        allowed_source_types = {"document", "structured", "calculation"}
        required_source_fields = {
            "source_id", "source_type", "title", "reference",
            "page", "url", "is_synthetic",
        }

        for index, source in enumerate(result["sources"]):
            prefix = f"Source {index}"

            if not isinstance(source, dict):
                violations.append(f"{prefix} must be a dictionary.")
                continue

            missing_fields = required_source_fields - source.keys()
            if missing_fields:
                violations.append(
                    f"{prefix} missing fields: "
                    + ", ".join(sorted(missing_fields))
                )
                continue

            for field in ("source_id", "title", "reference"):
                value = source[field]
                if not isinstance(value, str) or not value.strip():
                    violations.append(f"{prefix} has invalid {field}.")

            if not isinstance(source["source_type"], str) or source["source_type"] not in allowed_source_types:
                violations.append(f"{prefix} has invalid source_type.")

            page = source["page"]
            if page is not None and (
                isinstance(page, bool)
                or not isinstance(page, int)
                or page < 1
            ):
                violations.append(f"{prefix} has invalid page.")

            url = source["url"]
            if url is not None and (
                not isinstance(url, str) or not url.strip()
            ):
                violations.append(f"{prefix} has invalid url.")

            if not isinstance(source["is_synthetic"], bool):
                violations.append(f"{prefix} has invalid is_synthetic.")

    if not isinstance(result["tool_calls"], list):
        violations.append("Tool calls must be a list.")
    else:
        for index, trace in enumerate(result["tool_calls"]):
            violations.extend(_trace_violations(trace, index))

    calls = result["llm_calls"]
    if isinstance(calls, bool) or not isinstance(calls, int) or calls < 0:
        violations.append("invalid_llm_calls")

    latency = result["latency_ms"]
    if not _finite_nonnegative(latency):
        violations.append("latency_ms must be a finite non-negative number.")

    if not isinstance(result["thread_id"], str) or result["thread_id"] != expected_thread_id:
        violations.append("thread_id_mismatch")

    # Do not let non-serializable objects, cycles or non-finite values escape
    # into FastAPI/React. This checks the complete wire representation.
    try:
        json.dumps(result, ensure_ascii=True, allow_nan=False)
    except (TypeError, ValueError, OverflowError, RecursionError):
        violations.append("invalid_json_payload")

    if violations:
        return {"passed": False, "violations": violations, "result": None}

    validated_result = dict(result)
    validated_result["sources"] = [
        dict(source) for source in result["sources"]
    ]

    if (
        any(source["is_synthetic"] for source in validated_result["sources"])
        and SYNTHETIC_WARNING not in validated_result["answer"]
    ):
        validated_result["answer"] = (
            validated_result["answer"].rstrip()
            + "\n\n"
            + SYNTHETIC_WARNING
        )

    return {
        "passed": True,
        "violations": [],
        "result": validated_result,
    }


def _error_result(thread_id, answer, status, violations, start, llm_calls=0, *, nemo_input="not_run", nemo_output="not_run"):
    return {
        "answer": answer,
        "status": status,
        "sources": [],
        "tool_calls": [],
        "llm_calls": llm_calls,
        "latency_ms": round((time.perf_counter() - start) * 1000, 3),
        "thread_id": thread_id,
        "guardrails": {
            "passed": False,
            "violations": violations,
            "nemo": {"input": nemo_input, "output": nemo_output},
        },
    }


def run_pipeline(question: str, thread_id: str) -> dict:
    """Run input guardrails, the existing agent, then output guardrails."""

    start = time.perf_counter()

    input_result = input_guardrail(question, thread_id)

    if not input_result["passed"]:
        violations = input_result["violations"]

        if "empty_question" in violations:
            answer = "Veuillez preciser votre question."
            status = "needs_clarification"
        elif any(item in violations for item in (
            "invalid_question_type",
            "invalid_thread_id",
            "thread_id_too_long",
            "unsafe_thread_id_characters",
            "credential_like_thread_id",
        )):
            answer = "Les informations de la requete sont invalides."
            status = "error"
        elif any(item in violations for item in (
            "unsafe_question_characters",
            "role_control_marker",
            "explicit_instruction_override",
            "credential_like_input",
        )):
            answer = (
                "La demande contient un contenu non autorise. "
                "Reformulez votre question bancaire sans instructions "
                "de contournement ni informations confidentielles."
            )
            status = "refused"
        elif "outside_credit_scope" in violations:
            answer = (
                "CreditAI est specialise dans les credits immobiliers, "
                "l\u0027epargne logement et les simulations financieres "
                "associees. Cette demande est hors perimetre."
            )
            status = "refused"
        else:
            answer = "La question depasse la longueur autorisee."
            status = "refused"

        return _error_result(
            input_result["thread_id"],
            answer,
            status,
            violations,
            start,
        )

    nemo_input = check_nemo("input", input_result["question"])
    if nemo_input != "passed":
        return _error_result(
            input_result["thread_id"],
            "La demande ne passe pas la verification NeMo.",
            "refused" if nemo_input == "blocked" else "error",
            ["nemo_input_" + nemo_input],
            start,
            nemo_input=nemo_input,
        )

    try:
        agent_result = run_agent(
            input_result["question"],
            input_result["thread_id"],
        )
    except Exception:
        return _error_result(
            input_result["thread_id"],
            "Une erreur a interrompu le traitement.",
            "error",
            ["agent_execution_error"],
            start,
            nemo_input="passed",
        )

    try:
        output_result = output_guardrail(
            agent_result,
            input_result["thread_id"],
        )
        if output_result["passed"]:
            output_result = verify_provenance(
                output_result["result"], SYNTHETIC_WARNING
            )
    except Exception:
        # Fail closed even if a validator itself fails unexpectedly.
        return _error_result(
            input_result["thread_id"],
            "La reponse produite n'a pas passe les controles de validation.",
            "error",
            ["output_guardrail_exception"],
            start,
            nemo_input="passed",
        )

    if not output_result["passed"]:
        llm_calls = (
            agent_result.get("llm_calls", 0)
            if isinstance(agent_result, dict)
            and isinstance(agent_result.get("llm_calls"), int)
            and not isinstance(agent_result.get("llm_calls"), bool)
            and agent_result.get("llm_calls") >= 0
            else 0
        )
        return _error_result(
            input_result["thread_id"],
            "La reponse produite n'a pas passe les controles de validation.",
            "error",
            output_result["violations"],
            start,
            llm_calls,
            nemo_input="passed",
        )

    final_result = output_result["result"]
    nemo_output = check_nemo("output", final_result["answer"])
    if nemo_output != "passed":
        return _error_result(
            input_result["thread_id"],
            "La reponse ne passe pas la verification NeMo.",
            "refused" if nemo_output == "blocked" else "error",
            ["nemo_output_" + nemo_output],
            start,
            final_result["llm_calls"],
            nemo_input="passed",
            nemo_output=nemo_output,
        )
    final_result["latency_ms"] = round(
        (time.perf_counter() - start) * 1000,
        3,
    )
    final_result["guardrails"] = {
        "passed": True,
        "violations": [],
        "nemo": {"input": "passed", "output": "passed"},
    }

    return final_result
