import json
import re

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    ToolMessage,
)

from agent.assumptions import (
    normalize_question,
    has_explicit_debt_assumption,
)

from agent.fast_financial import (
    AMOUNT,
    RATE,
    parsed_number,
    equal,
    verified_calculation,
)

from agent.financial_response import format_tnd
from agent.rate_policy import number
from agent.sequential_policy import make_call, complete


INITIAL = re.compile(
    rf"mon (?:revenu|salaire) mensuel "
    rf"(?:est de|de) (?P<income>{AMOUNT}) tnd"
    r"(?:,\s*| et )mes dettes(?: mensuelles)?"
    rf"(?: existantes)? (?:sont de|representent|de) "
    rf"(?P<debt>{AMOUNT}) tnd(?: par mois)?[.,]\s*"
    r"en supposant un taux d'endettement(?: maximal)? "
    rf"de (?P<ratio>{RATE})\s*%,\s*"
    r"calcule ma capacite(?: mensuelle)?"
    r"(?: de remboursement)?"
)


FOLLOWUP = re.compile(
    r"(?:et si )?mes dettes(?: mensuelles)? "
    r"(?P<direction>augmentent|diminuent) de "
    rf"(?P<delta>{AMOUNT}) tnd\s*[?.]\s*"
    r"(?:garde|conserve) le meme revenu et "
    r"le meme taux suppose[.,]\s*"
    r"recalcule ma capacite(?: mensuelle)?"
    r"(?: de remboursement)?"
)


def normalized(question):
    return " ".join(
        normalize_question(question).split()
    ).rstrip(".?")


def explicit_context(question):
    match = INITIAL.fullmatch(normalized(question))

    if match is None:
        return None

    income = parsed_number(match.group("income"))
    debt = parsed_number(match.group("debt"))
    rate = parsed_number(match.group("ratio"))

    if income is None or debt is None or rate is None:
        return None

    ratio = rate / 100

    if income <= 0 or debt < 0 or not 0 < ratio <= 1:
        return None

    if not has_explicit_debt_assumption(
        question, float(ratio)
    ):
        return None

    return {
        "income": income,
        "debt": debt,
        "ratio": ratio,
    }


def updated_context(question, previous):
    match = FOLLOWUP.fullmatch(normalized(question))

    if match is None or previous is None:
        return None

    delta = parsed_number(match.group("delta"))

    if delta is None or delta < 0:
        return None

    if match.group("direction") == "diminuent":
        delta = -delta

    debt = previous["debt"] + delta

    if debt < 0:
        return None

    return {
        "income": previous["income"],
        "debt": debt,
        "ratio": previous["ratio"],
    }


def expected_arguments(context):
    return {
        "monthly_income_tnd": float(context["income"]),
        "existing_monthly_debt_tnd": float(context["debt"]),
        "max_debt_ratio": float(context["ratio"]),
    }


def matching_parameters(arguments, context):
    return (
        equal(arguments.get("monthly_income_tnd"), context["income"])
        and equal(
            arguments.get("existing_monthly_debt_tnd"),
            context["debt"],
        )
        and equal(arguments.get("max_debt_ratio"), context["ratio"])
    )


def verified_result(result, context):
    if not verified_calculation(
        {"result": result},
        "CALC_DEBT_001",
    ):
        return False

    data = result.get("data", {})

    payment = number(data.get("max_monthly_payment_tnd"))

    return (
        matching_parameters(data, context)
        and data.get("debt_ratio_origin") == "user_assumption"
        and payment is not None
        and payment >= 0
    )


def split_turns(messages):
    turns = []

    for message in messages:
        if isinstance(message, HumanMessage):
            turns.append([message])
        elif turns:
            turns[-1].append(message)

    return turns


def verified_historical_turn(turn, context):
    calls = []
    results = []

    for message in turn[1:]:
        if isinstance(message, AIMessage):
            calls.extend(
                call for call in message.tool_calls
                if call.get("name") == "calculate_debt_capacity"
            )

        elif (
            isinstance(message, ToolMessage)
            and message.name == "calculate_debt_capacity"
        ):
            results.append(message)

    if len(calls) != 1 or len(results) != 1:
        return False

    call = calls[0]
    result_message = results[0]

    if call.get("id") != result_message.tool_call_id:
        return False

    if not matching_parameters(call.get("args", {}), context):
        return False

    try:
        result = json.loads(result_message.content)

        if not isinstance(result, dict):
            return False

        return verified_result(result, context)

    except (ValueError, TypeError, KeyError):
        return False


def resolve_memory(state):
    turns = split_turns(state.get("messages", []))

    if not turns:
        return False, None

    question = turns[-1][0].content

    if FOLLOWUP.fullmatch(normalized(question)) is None:
        return False, None

    previous = None

    for turn in turns[:-1]:
        historical_question = turn[0].content

        context = explicit_context(historical_question)

        if context is None:
            context = updated_context(
                historical_question,
                previous,
            )

        if context is not None and verified_historical_turn(
            turn, context
        ):
            previous = context
        else:
            previous = None

    return True, updated_context(question, previous)


def try_memory_plan(state, traces):
    if traces:
        return None

    recognized, context = resolve_memory(state)

    if not recognized:
        return None

    if context is None:
        return complete(
            "Je ne dispose pas d'un calcul precedent "
            "verifie dans cette conversation. Veuillez "
            "preciser votre revenu, vos dettes et votre "
            "hypothese de taux d'endettement.",
            "needs_clarification",
            "verified_memory_missing",
        )

    return make_call(
        "calculate_debt_capacity",
        expected_arguments(context),
    )


def contextual_debt_authorized(state, arguments):
    recognized, context = resolve_memory(state)

    return (
        recognized
        and context is not None
        and matching_parameters(arguments, context)
    )


def try_memory_finalization(state, traces):
    recognized, context = resolve_memory(state)

    if not recognized or context is None:
        return None

    if len(traces) != 1:
        return None

    trace = traces[0]

    if trace.get("tool_name") != "calculate_debt_capacity":
        return None

    result = trace.get("result", {})

    if not (
        matching_parameters(
            trace.get("arguments", {}),
            context,
        )
        and verified_result(result, context)
    ):
        return complete(
            "Le nouveau calcul n'a pas pu etre verifie.",
            "abstained",
            "contextual_calculation_unverified",
        )

    data = result["data"]

    answer = (
        "Revenu mensuel conserve : "
        + format_tnd(context["income"])
        + ". Nouvelles charges mensuelles : "
        + format_tnd(context["debt"])
        + ". Taux d'endettement conserve : "
        + str(context["ratio"] * 100)
        + " %.\n\nNouvelle capacite mensuelle de remboursement : "
        + format_tnd(data["max_monthly_payment_tnd"])
        + ".\n\nLe taux reste une hypothese fournie par "
        "l'utilisateur, et non une regle bancaire verifiee. "
        "Ce calcul ne constitue pas une decision d'octroi."
    )

    return complete(
        answer,
        "answered",
        "grounded_contextual_debt_response",
    )
