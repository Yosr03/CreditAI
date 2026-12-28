"""Complete explicit, fixed-principal synthetic-rate simulations using actual tools."""
import re
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage
from agent.assumptions import normalize_question
from agent.fast_financial import (
    AMOUNT, parsed_number, equal, synthetic_rate_trace, verified_calculation,
)
from agent.rate_policy import number, authorize_simulation_rate
from agent.finalizer import finalize_response, ensure_synthetic_disclosure

REQUEST = re.compile(
    rf"simul(?:e|ez|er) (?:un |le )?credit direct(?: de)? "
    rf"(?P<amount>{AMOUNT}) (?:tnd|dt) sur (?P<duration>\d+) "
    r"(?P<unit>mois|ans?) "
    r"(?:avec le taux de|au taux de|en utilisant) la grille "
    r"(?:de taux )?synthetique(?:s)?(?: pedagogique(?:s)?)?"
)


def parameters(state):
    question = next((m.content for m in reversed(state.get("messages", []))
                     if isinstance(m, HumanMessage)), "")
    if not isinstance(question, str):
        return None
    text = " ".join(normalize_question(question).split()).rstrip(".?!").strip()
    match = REQUEST.fullmatch(text)
    if match is None:
        return None
    amount = parsed_number(match["amount"])
    duration = int(match["duration"]) * (1 if match["unit"] == "mois" else 12)
    if amount is None or amount <= 0 or amount.quantize(number("0.001")) != amount:
        return None
    principal = float(amount)
    if duration <= 0 or number(principal) != amount:
        return None
    return question, principal, duration


def terminal(status="abstained"):
    answer = ("La simulation ne peut pas etre verifiee avec la grille "
              "synthetique consultee. Aucun montant ne peut etre confirme.")
    return {"status": status, "answer": answer,
            "stop_reason": "synthetic_direct_unverified",
            "messages": [AIMessage(content=answer)]}


def call(name, args, state):
    return {"messages": [AIMessage(content="", tool_calls=[{
        "name": name, "args": args, "id": uuid4().hex, "type": "tool_call"
    }])], "llm_calls": state.get("llm_calls", 0)}


def verified_simulation_arguments(params, traces):
    question, amount, duration = params
    if len(traces) < 1:
        return None
    trace = traces[0]
    if not synthetic_rate_trace(trace, duration, number(amount)):
        return None
    bands = trace["result"]["data"]["rate_bands"]
    rate = number(bands[0]["annual_nominal_rate_pct"])
    if rate is None or rate < 0 or number(float(rate)) != rate:
        return None
    args = {"amount_tnd": amount, "duration_months": duration,
            "annual_nominal_rate_pct": float(rate)}
    auth = authorize_simulation_rate(question, args, [trace])
    if auth is None or auth.get("origin") != "synthetic_rate_grid":
        return None
    return args


def try_synthetic_direct_plan(state, traces):
    try:
        params = parameters(state)
        if params is None:
            return None
        _, amount, duration = params
        if not traces:
            if not state.get("messages") or not isinstance(state["messages"][-1], HumanMessage):
                return None
            return call("get_credit_rates", {
                "product_id": "HOME_DIRECT", "amount_tnd": amount,
                "duration_months": duration}, state)
        if len(traces) != 1 or traces[0].get("tool_name") != "get_credit_rates":
            return None
        args = verified_simulation_arguments(params, traces)
        if args is None:
            return terminal()
        return call("simulate_credit", args, state)
    except (KeyError, ValueError, TypeError, ArithmeticError, AttributeError):
        return terminal()


def try_synthetic_direct_finalization(state, traces):
    try:
        params = parameters(state)
        if params is None or not traces:
            return None
        # A single successful rate lookup must continue through the tools node.
        if len(traces) == 1 and traces[0].get("tool_name") == "get_credit_rates":
            return None if verified_simulation_arguments(params, traces) else terminal()
        if len(traces) != 2 or traces[1].get("tool_name") != "simulate_credit":
            return terminal()
        args = verified_simulation_arguments(params, traces)
        trace = traces[1]
        if args is None or not verified_calculation(trace, "CALC_SIM_001"):
            return terminal()
        actual, data = trace["arguments"], trace["result"]["data"]
        rate_id = traces[0]["result"]["data"]["rate_bands"][0]["rate_id"]
        if not (
            all(equal(actual.get(k), number(v)) and equal(data.get(k), number(v))
                for k, v in args.items())
            and actual.get("target_monthly_payment_tnd") is None
            and data.get("mode") == "direct"
            and data.get("rate_origin") == "synthetic_rate_grid"
            and rate_id in data.get("rate_references", [])
            and not data.get("grid_optimization")
            and data.get("fees_included") is False
            and data.get("insurance_included") is False
            and all(number(data.get(k)) is not None and number(data[k]) >= 0
                    for k in ("monthly_payment_tnd", "total_repayment_tnd", "total_interest_tnd"))
            and number(data["monthly_payment_tnd"]) > 0
        ):
            return terminal()
        result = finalize_response("Simulation effectuee par les outils.", "answered",
                                   traces, question=params[0])
        if result.get("status") != "answered" or result.get("stop_reason") != "grounded_financial_response":
            return terminal()
        result["answer"] = ensure_synthetic_disclosure(result["answer"], result["sources"])
        result["messages"] = [AIMessage(content=result["answer"])]
        return result
    except (KeyError, ValueError, TypeError, ArithmeticError, AttributeError):
        return terminal()
