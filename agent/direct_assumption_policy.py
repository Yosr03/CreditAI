"""Deterministic direct simulations for the previously uncovered rate phrasing.

The existing rate policy already treats 'taux suppose de X %' as an
annual rate assumption. The response explicitly states this interpretation.
No official bank rate, missing amount or duration is inferred.
"""
import math
import re
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage
from agent.assumptions import normalize_question
from agent.fast_financial import AMOUNT, RATE, parsed_number, simulation_matches
from agent.rate_policy import explicit_annual_rates, number
from agent.finalizer import finalize_response

# Introduce the previously unsupported wording without replacing the
# established explicit-annual, multi-tool or contextual workflows.
DIRECT_ASSUMED = re.compile(
    rf"simul(?:e|er|ez) (?:un )?(?:credit|pret)(?: de)? "
    rf"(?P<amount>{AMOUNT}) tnd sur (?P<duration>[0-9]+) mois "
    rf"(?:au|avec un) taux (?:d'interet )?(?:suppose|hypothetique) de "
    rf"(?P<rate>{RATE})\s*%"
)


def request_match(question):
    text = " ".join(normalize_question(question).split()).rstrip(".?!").strip()
    return DIRECT_ASSUMED.fullmatch(text)


def latest_question(state):
    return next(
        (message.content for message in reversed(state.get("messages", []))
         if isinstance(message, HumanMessage)), ""
    )


def complete(answer, status, reason):
    return {"answer": answer, "status": status, "stop_reason": reason,
            "messages": [AIMessage(content=answer)]}


def verified_arguments(question, match):
    try:
        amount = parsed_number(match["amount"])
        rate = parsed_number(match["rate"])
        duration = int(match["duration"])
        if (
            amount is None or amount <= 0 or amount != amount.quantize(number("0.001"))
            or rate is None or rate < 0 or duration <= 0
            or explicit_annual_rates(question) != {rate}
        ):
            return None
        amount_float, rate_float = float(amount), float(rate)
        if (not math.isfinite(amount_float) or not math.isfinite(rate_float)
                or number(amount_float) != amount or number(rate_float) != rate):
            return None
        return {"amount_tnd": amount_float, "duration_months": duration,
                "annual_nominal_rate_pct": rate_float}
    except (ValueError, TypeError, ArithmeticError):
        return None


def try_direct_assumption_plan(state, traces):
    if traces or not state.get("messages") or not isinstance(state["messages"][-1], HumanMessage):
        return None
    question = latest_question(state)
    match = request_match(question)
    if match is None:
        return None
    args = verified_arguments(question, match)
    if args is None:
        return complete("Veuillez fournir un montant positif en TND (au plus trois décimales), une durée positive en mois et un taux annuel supposé valide.",
                        "needs_clarification", "direct_assumption_invalid")
    return {"messages": [AIMessage(content="", tool_calls=[{
        "name": "simulate_credit", "args": args, "id": uuid4().hex, "type": "tool_call",
    }])], "llm_calls": state.get("llm_calls", 0)}


def try_direct_assumption_finalization(state, traces):
    question = latest_question(state)
    match = request_match(question)
    if match is None:
        return None
    incomplete = lambda: complete(
        "La simulation n'a pas pu être vérifiée. Aucun montant ne peut être confirmé.",
        "abstained", "direct_assumption_unverified"
    )
    try:
        args = verified_arguments(question, match)
        if args is None or len(traces) != 1:
            return incomplete()
        trace = traces[0]
        if trace.get("tool_name") != "simulate_credit" or trace.get("arguments") != args:
            return incomplete()
        if trace.get("result", {}).get("status") == "error":
            return complete("La simulation est temporairement indisponible.",
                            "error", "direct_assumption_tool_error")
        if not simulation_matches(trace, match.groupdict()):
            return incomplete()
        data = trace["result"]["data"]
        for field in ("monthly_payment_tnd", "total_repayment_tnd", "total_interest_tnd"):
            value = number(data.get(field))
            if value is None or value < 0:
                return incomplete()
        result = finalize_response("Calcul financier effectué par les outils.",
                                   "answered", traces, question=question)
        if result.get("status") != "answered" or result.get("stop_reason") != "grounded_financial_response":
            return incomplete()
        result["answer"] += "\n\nLe taux supposé indiqué est interprété comme un taux annuel nominal pour cette simulation."
        result["messages"] = [AIMessage(content=result["answer"])]
        return result
    except (KeyError, ValueError, TypeError, ArithmeticError, AttributeError):
        return incomplete()
