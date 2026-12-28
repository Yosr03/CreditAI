"""Ground simple PEL catalogue requests in their actual tool results."""
import math
import re
from collections import defaultdict
from decimal import Decimal
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage

from agent.assumptions import normalize_question
from guardrails.provenance import valid_source


# Full-match only: do not intercept eligibility, comparisons, rates requested
# as current official offers, simulations, compound queries or follow-ups.
PRODUCT = r"(?:plans? (?:d'|de )epargne logement(?: classique)?|pel(?: classique)?)"
LIST_REQUEST = re.compile(
    rf"(?:quels sont les |quelles sont les |liste(?:z)? les |"
    rf"affiche(?:z)? les |presente(?:z)? les |donne(?:z)?(?:-moi)? les |"
    rf"montre(?:z)?(?:-moi)? les )?{PRODUCT}"
    r"(?: (?:disponibles|proposes|du catalogue))?"
    r"(?: (?:de|sur|pour) (?P<duration>[1-9]\d{0,2}) (?P<unit>mois|ans))?"
    r"(?: (?:de la |en |pour la )?categorie (?P<category>[a-z]))?"
    r"(?: (?:de la |chez la |chez )?bh bank)?"
)

MONEY_FIELDS = (
    "min_monthly_savings_tnd", "min_total_savings_tnd",
    "normal_credit_tnd", "complementary_credit_tnd",
)
RATE_FIELDS = ("normal_annual_rate_pct", "complementary_annual_rate_pct")


def parse_savings_request(question):
    text = " ".join(normalize_question(question).split()).rstrip("?.!").strip()
    match = LIST_REQUEST.fullmatch(text)
    if match is None:
        return None
    args = {}
    if match["duration"]:
        duration = int(match["duration"])
        args["savings_duration_months"] = duration * (12 if match["unit"] == "ans" else 1)
    if match["category"]:
        args["category"] = match["category"].upper()
    return args


def latest_question(state):
    return next(
        (message.content for message in reversed(state.get("messages", []))
         if isinstance(message, HumanMessage)),
        "",
    )


def try_savings_plan(state, traces):
    if traces or not state.get("messages") or not isinstance(state["messages"][-1], HumanMessage):
        return None
    args = parse_savings_request(latest_question(state))
    if args is None:
        return None
    return {
        "messages": [AIMessage(content="", tool_calls=[{
            "name": "get_savings_plans",
            "args": args,
            "id": uuid4().hex,
            "type": "tool_call",
        }])],
        "llm_calls": state.get("llm_calls", 0),
    }


def _number(value):
    return (
        not isinstance(value, bool) and isinstance(value, (int, float))
        and math.isfinite(value) and value >= 0
    )


def _positive_integer(value):
    return type(value) is int and value > 0


def verified_plans(result, args):
    """Validate each row, its filters and its exact source correspondence."""
    if not isinstance(result, dict) or result.get("status") != "ok":
        return None
    data, sources = result.get("data"), result.get("sources")
    if not isinstance(data, dict) or not isinstance(sources, list):
        return None
    plans = data.get("plans")
    if (
        data.get("product_id") != "HOME_SAVINGS"
        or data.get("eligibility_confirmed") is not False
        or "complementary_independent_availability" not in data
        or data["complementary_independent_availability"] is not None
        or data.get("is_synthetic") is not False
        or not isinstance(plans, list) or not plans
        or type(data.get("count")) is not int or data["count"] != len(plans)
        or len(sources) != len(plans)
        or not all(valid_source(source) for source in sources)
    ):
        return None
    refs = set()
    ids = set()
    combos = set()
    for plan in plans:
        if not isinstance(plan, dict):
            return None
        identifier = plan.get("plan_id")
        category = plan.get("category")
        source_id = plan.get("source_id")
        if not all(isinstance(value, str) and value.strip() for value in (identifier, category, source_id)):
            return None
        # These identifiers and categories are rendered verbatim. Restrict them
        # to simple tokens rather than accepting arbitrary text from a tool.
        if not re.fullmatch(r"[A-Z0-9_-]+", identifier) or not re.fullmatch(r"[A-Z0-9_-]+", category):
            return None
        if not re.fullmatch(r"[A-Z0-9_-]+", source_id):
            return None
        duration = plan.get("savings_duration_months")
        repayment = plan.get("max_repayment_months")
        if (
            plan.get("product_id") != "HOME_SAVINGS"
            or plan.get("is_synthetic") is not False
            or not _positive_integer(duration)
            or not _positive_integer(repayment)
            or not all(_number(plan.get(field)) for field in MONEY_FIELDS + RATE_FIELDS)
            or identifier in ids or (duration, category) in combos
            or ("savings_duration_months" in args and duration != args["savings_duration_months"])
            or ("category" in args and category != args["category"])
        ):
            return None
        matching = [source for source in sources
                    if source["reference"] == identifier
                    and source["source_id"] == source_id
                    and source["source_type"] == "structured"
                    and source["is_synthetic"] is False]
        if len(matching) != 1:
            return None
        refs.add((source_id, identifier))
        ids.add(identifier)
        combos.add((duration, category))
    if refs != {(s["source_id"], s["reference"]) for s in sources}:
        return None
    return plans


def fmt(value):
    # Human-readable French decimal format, without silently rounding values.
    rendered = format(Decimal(str(value)), ",f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered.replace(",", " ").replace(".", ",")


def range_text(values, unit=""):
    lo, hi = min(values), max(values)
    return fmt(lo) + unit if lo == hi else f"{fmt(lo)} à {fmt(hi)}{unit}"


def render_plans(plans, args):
    groups = defaultdict(list)
    for plan in plans:
        groups[plan["savings_duration_months"]].append(plan)
    lines = [f"Le catalogue documenté contient {len(plans)} combinaison(s) de Plan Épargne Logement (PEL) correspondant à votre recherche."]
    for duration, group in sorted(groups.items()):
        categories = ", ".join(sorted(row["category"] for row in group))
        lines.extend([
            "",
            f"Épargne sur {duration} mois ({len(group)} combinaison(s))",
            f"• Catégories : {categories}.",
            f"• Épargne mensuelle minimale : {range_text([p['min_monthly_savings_tnd'] for p in group], ' TND')}.",
            f"• Crédit normal inscrit : {range_text([p['normal_credit_tnd'] for p in group], ' TND')}.",
            f"• Crédit complémentaire inscrit : {range_text([p['complementary_credit_tnd'] for p in group], ' TND')}.",
        ])
    if len(plans) == 1:
        plan = plans[0]
        lines.extend(["", f"Référence : {plan['plan_id']}.",
                      f"Épargne totale minimale : {fmt(plan['min_total_savings_tnd'])} TND."])
    elif args and len(plans) <= 9:
        lines.extend(["", "Détail des combinaisons (épargne mensuelle minimale / crédit normal / crédit complémentaire) :"])
        for plan in sorted(plans, key=lambda row: (row["savings_duration_months"], row["category"])):
            lines.append(f"• {plan['plan_id']} ({plan['savings_duration_months']} mois) : "
                         f"{fmt(plan['min_monthly_savings_tnd'])} / "
                         f"{fmt(plan['normal_credit_tnd'])} / "
                         f"{fmt(plan['complementary_credit_tnd'])} TND.")
    lines.extend([
        "",
        f"Taux normal documenté : {range_text([p['normal_annual_rate_pct'] for p in plans], ' %')}.",
        f"Taux complémentaire documenté : {range_text([p['complementary_annual_rate_pct'] for p in plans], ' %')}.",
        f"Durée maximale de remboursement : {range_text([p['max_repayment_months'] for p in plans], ' mois')}.",
        "La date d'application actuelle des taux n'est pas confirmée.",
        "Ces montants ne constituent ni une validation de votre éligibilité ni un accord de crédit. La disponibilité indépendante du crédit complémentaire n'est pas établie.",
        "Sources : " + ", ".join(sorted({p["source_id"] for p in plans})) + ".",
        "Le catalogue bancaire permet de consulter le détail des combinaisons.",
    ])
    return "\n".join(lines)


def complete(answer, status, reason):
    return {"answer": answer, "status": status, "stop_reason": reason,
            "messages": [AIMessage(content=answer)]}


def try_savings_finalization(state, traces):
    args = parse_savings_request(latest_question(state))
    if args is None:
        return None
    if (len(traces) != 1 or traces[0].get("tool_name") != "get_savings_plans"
            or traces[0].get("arguments") != args):
        return complete("La consultation du catalogue n'a pas pu être vérifiée.",
                        "abstained", "savings_trace_mismatch")
    result = traces[0].get("result")
    if isinstance(result, dict) and result.get("status") == "not_found":
        return complete("Aucune combinaison du catalogue documenté ne correspond aux critères demandés.",
                        "abstained", "savings_not_found")
    if isinstance(result, dict) and result.get("status") == "error":
        return complete("Le catalogue d'épargne est temporairement indisponible.",
                        "error", "savings_tool_error")
    try:
        plans = verified_plans(result, args)
        if plans is not None:
            return complete(render_plans(plans, args), "answered", "grounded_savings_catalog")
    except (KeyError, ValueError, TypeError, ArithmeticError):
        pass
    return complete("Les données du catalogue n'ont pas pu être vérifiées. Aucun montant ni taux ne peut être confirmé.",
                    "abstained", "savings_evidence_unverified")
