import re

from langchain_core.messages import AIMessage, HumanMessage

from agent.assumptions import normalize_question
from agent.finalizer import finalize_response
from agent.rate_policy import number


# Full-request matching deliberately limits the fast path.
# Unsupported or composite requests retain normal LLM processing.

AMOUNT = r"(?:\d{1,3}(?: \d{3})+|\d+)(?:[.,]\d+)?"

RATE = r"\d+(?:[.,]\d+)?"

DIRECT = re.compile(
    rf"simul(?:e|er|ez) "
    rf"(?:un )?(?:credit|pret)(?: de)? "
    rf"(?P<amount>{AMOUNT}) tnd "
    rf"sur (?P<duration>\d+) mois "
    rf"(?:au|avec un) taux annuel "
    rf"(?:suppose|hypothetique) de "
    rf"(?P<rate>{RATE})\s*%"
)

DEBT_PREFIX = (
    rf"mon (?:revenu|salaire) mensuel "
    rf"(?:est de|de) (?P<income>{AMOUNT}) tnd "
    rf"et mes dettes(?: mensuelles)?(?: existantes)? "
    rf"(?:sont de|de) (?P<debt>{AMOUNT}) tnd[.,] "
    rf"en supposant un taux d'endettement(?: maximal)? "
    rf"de (?P<ratio>{RATE})\s*%, "
)

DEBT = re.compile(
    DEBT_PREFIX
    + r"calcule ma capacite(?: mensuelle)? de remboursement"
)

INVERSE = re.compile(
    DEBT_PREFIX
    + r"calcule ma capacite(?: mensuelle)? de remboursement "
    + r"puis (?:le )?(?:montant|capital) maximal "
    + r"(?:que je peux emprunter|empruntable) "
    + rf"sur (?P<duration>\d+) mois,? "
    + rf"(?:avec un|au) taux annuel "
    + rf"(?:suppose|hypothetique) de (?P<rate>{RATE})\s*%"
)


def parsed_number(value):
    return number(value.replace(" ", "").replace(",", "."))


def equal(value, expected):
    actual = number(value)
    return actual is not None and actual == expected


def verified_calculation(trace, source_id):

    result = trace.get("result", {})

    if result.get("status") != "ok":
        return False

    if not isinstance(result.get("data"), dict):
        return False

    sources = result.get("sources", [])

    return bool(sources) and all(
        source.get("source_id") == source_id
        and source.get("source_type") == "calculation"
        and source.get("is_synthetic") is False
        for source in sources
    )


def debt_matches(trace, values):

    if not verified_calculation(trace, "CALC_DEBT_001"):
        return False

    args = trace["arguments"]
    data = trace["result"]["data"]

    income = parsed_number(values["income"])
    debt = parsed_number(values["debt"])
    ratio = parsed_number(values["ratio"]) / 100

    payment = number(data.get("max_monthly_payment_tnd"))

    return (
        equal(args.get("monthly_income_tnd"), income)
        and equal(args.get("existing_monthly_debt_tnd"), debt)
        and equal(args.get("max_debt_ratio"), ratio)
        and equal(data.get("existing_monthly_debt_tnd"), debt)
        and data.get("debt_ratio_origin") == "user_assumption"
        and payment is not None
        and payment >= 0
    )


def simulation_matches(trace, values, payment=None):

    if not verified_calculation(trace, "CALC_SIM_001"):
        return False

    args = trace["arguments"]
    data = trace["result"]["data"]

    duration = parsed_number(values["duration"])
    rate = parsed_number(values["rate"])

    if not (
        equal(args.get("duration_months"), duration)
        and equal(args.get("annual_nominal_rate_pct"), rate)
        and equal(data.get("duration_months"), duration)
        and equal(data.get("annual_nominal_rate_pct"), rate)
        and data.get("rate_origin") == "user_assumption"
        and not data.get("grid_optimization")
        and data.get("fees_included") is False
        and data.get("insurance_included") is False
    ):
        return False

    if payment is None:
        amount = parsed_number(values["amount"])

        return (
            data.get("mode") == "direct"
            and equal(args.get("amount_tnd"), amount)
            and equal(data.get("amount_tnd"), amount)
            and args.get("target_monthly_payment_tnd") is None
        )

    return (
        payment > 0
        and data.get("mode") == "inverse"
        and args.get("amount_tnd") is None
        and equal(
            args.get("target_monthly_payment_tnd"),
            payment,
        )
        and equal(data.get("monthly_payment_tnd"), payment)
    )


def try_fast_financial(state, traces):
    # Finalize only complete, explicit and verified calculations.

    try:
        humans = [
            msg for msg in state.get("messages", [])
            if isinstance(msg, HumanMessage)
        ]

        # Follow-up and contextual requests preserve normal routing.
        if len(humans) != 1:
            return None

        question = humans[0].content

        if not isinstance(question, str):
            return None

        text = " ".join(normalize_question(question).split())
        text = text.rstrip(".?").strip()

        names = [trace.get("tool_name") for trace in traces]

        match = DIRECT.fullmatch(text)

        if match is not None:
            if names != ["simulate_credit"]:
                return None

            if not simulation_matches(traces[0], match.groupdict()):
                return None

        else:
            match = DEBT.fullmatch(text)

            if match is not None:
                if names != ["calculate_debt_capacity"]:
                    return None

                if not debt_matches(traces[0], match.groupdict()):
                    return None

            else:
                match = INVERSE.fullmatch(text)

                if match is None:
                    return None

                if names != [
                    "calculate_debt_capacity",
                    "simulate_credit",
                ]:
                    return None

                values = match.groupdict()

                if not debt_matches(traces[0], values):
                    return None

                payment = number(
                    traces[0]["result"]["data"][
                        "max_monthly_payment_tnd"
                    ]
                )

                if not simulation_matches(
                    traces[1], values, payment
                ):
                    return None

        # Reuse existing status resolution, financial renderer,
        # source aggregation and assumption disclosures.
        result = finalize_response(
            "Calcul financier effectue par les outils.",
            "answered",
            traces,
            question=question,
        )

        if (
            result.get("status") != "answered"
            or result.get("stop_reason")
            != "grounded_financial_response"
        ):
            return None

        # The real answer is retained in conversational memory.
        result["messages"] = [
            AIMessage(content=result["answer"])
        ]

        return result

    except (KeyError, ValueError, TypeError, ArithmeticError, AttributeError):
        # Invalid or incomplete evidence must never activate fast finalization.
        return None
