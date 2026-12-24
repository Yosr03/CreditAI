import math
import time

from agent.runner import run_agent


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

    if not isinstance(thread_id, str) or not thread_id.strip():
        violations.append("invalid_thread_id")
    elif len(thread_id) > MAX_THREAD_ID_LENGTH:
        violations.append("thread_id_too_long")

    return {
        "passed": not violations,
        "violations": violations,
        "question": question.strip() if isinstance(question, str) else "",
        "thread_id": thread_id.strip() if isinstance(thread_id, str) else "",
    }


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

    if result["status"] not in ALLOWED_STATUSES:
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

            if source["source_type"] not in allowed_source_types:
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

    calls = result["llm_calls"]
    if isinstance(calls, bool) or not isinstance(calls, int) or calls < 0:
        violations.append("invalid_llm_calls")

    latency = result["latency_ms"]
    if (
        isinstance(latency, bool)
        or not isinstance(latency, (int, float))
        or not math.isfinite(latency)
        or latency < 0
    ):
        violations.append("latency_ms must be a finite non-negative number.")

    if result["thread_id"] != expected_thread_id:
        violations.append("thread_id_mismatch")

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


def _error_result(thread_id, answer, status, violations, start, llm_calls=0):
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
        )):
            answer = "Les informations de la requete sont invalides."
            status = "error"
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
        )

    output_result = output_guardrail(
        agent_result,
        input_result["thread_id"],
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
        )

    final_result = output_result["result"]
    final_result["latency_ms"] = round(
        (time.perf_counter() - start) * 1000,
        3,
    )
    final_result["guardrails"] = {
        "passed": True,
        "violations": [],
    }

    return final_result
