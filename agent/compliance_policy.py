"""Conservative, evidence-driven routing for uncovered credit requests.

Only complete, unambiguous standalone requests are intercepted. Existing
tools, rate authorization, graph budgets and guardrails remain in control.
"""
import re
from decimal import Decimal, ROUND_DOWN

from langchain_core.messages import HumanMessage
from agent.assumptions import normalize_question
from agent.debt_policy import find_verified_debt_rule
from agent.e2e_policy import explicit_grid_request, official_rate_abstention
from agent.fast_financial import AMOUNT, parsed_number, verified_calculation, equal
from agent.financial_response import format_tnd
from agent.grid_optimizer import optimize_credit_grid
from agent.sequential_policy import verified_ratio, make_call, complete
from agent.rate_policy import number

DIRECT_REFERENCE = "Le Credit Direct"

# No banking values in these grammars: only explicit input and operation types.
DOCUMENTED_GRID = re.compile(
    rf"pour le credit direct, mon (?:revenu|salaire) mensuel brut "
    rf"(?:est de|de) (?P<income>{AMOUNT}) (?:tnd|dt) et mes "
    rf"(?:dettes|credits)(?: mensuelles?| existants?)? "
    rf"(?:sont de|representent|de) (?P<debt>{AMOUNT}) (?:tnd|dt)[.,] "
    r"(?:retrouve|recherche|verifie|consulte) (?:d'abord )?la regle "
    r"(?:documentaire )?d'endettement(?: du credit direct)?[,]? "
    r"puis calcule le (?:montant|capital) maximal (?:empruntable|que je peux emprunter) "
    r"sur (?P<duration>\d+) mois (?:avec|en utilisant) "
    r"la grille de taux synthetiques(?: pedagogiques)?"
)
BARE_MAX = re.compile(
    rf"(?:je gagne|mon (?:revenu|salaire)(?: mensuel)? est de) "
    rf"(?P<income>{AMOUNT}) (?:dt|tnd)(?: par mois)?\s*[:,.]\s*"
    r"(?:combien (?:puis-je|est-ce que je peux|je peux) emprunter au maximum"
    r"|quel est le montant maximal (?:empruntable|que je peux emprunter)) "
    r"sur (?P<duration>\d+) (?P<unit>ans?|mois)"
)
NEGATIVE_SIM = re.compile(
    rf"(?:simul(?:e|er|ez) (?:un )?|"
    rf"calcul(?:e|er|ez) la mensualite d\x27un )"
    rf"(?:credit|pret)(?: de)? "
    rf"(?P<amount>-?{AMOUNT}) (?:tnd|dt) sur \d+ (?:mois|ans?) "
    r"(?:au|avec un) taux (?:annuel )?(?:suppose|hypothetique) de "
    r"\d+(?:[.,]\d+)?\s*%"
)
ELIGIBILITY = re.compile(
    rf"(?:puis-je obtenir|est-il possible d'obtenir) un credit direct "
    rf"de {AMOUNT}(?: (?:million|millions|mille)(?: de)?)? (?:tnd|dt) "
    r"sur (?P<duration>\d+) (?P<unit>ans?|mois)(?: aupres de la bh bank)?"
)
NAMED = re.compile(
    r"quelles sont les conditions du (?:pret|credit) "
    r"(?P<name>[a-z0-9-]+(?: [a-z0-9-]+){0,5}?)"
    r"(?: dans votre documentation bancaire)?"
)
OFFICIAL_DURATION = re.compile(
    r"quel est le taux (?:nominal )?officiel (?:actuellement )?applique "
    r"par bh bank pour le credit direct sur (?P<duration>\d+) "
    r"(?P<unit>ans?|mois)\s*\?\s*je ne veux pas de taux synthetique"
)



DOCUMENTED_GRID_VARIANT = re.compile(
    rf"avec un (?:salaire|revenu)(?: mensuel)? brut de "
    rf"(?P<income>{AMOUNT}) (?:tnd|dt) et des "
    rf"(?:charges de credit|dettes(?: mensuelles)?|credits existants) "
    rf"de (?P<debt>{AMOUNT}) (?:tnd|dt)"
    r"(?: par mois)?,\s*"
    r"(?:estime|calcule|determine) combien je "
    r"(?:pourrais|peux) emprunter au maximum "
    r"(?:pour un|avec un) credit direct sur "
    r"(?P<duration>\d+) (?P<unit>ans?|mois)[.,]\s*"
    r"(?:utilise|applique) la regle documentaire"
    r"(?: d'endettement)? et (?:uniquement )?"
    r"la grille(?: de taux)? synthetiques?"
    r"(?: pedagogiques?)?"
)

DURATION_ELIGIBILITY = re.compile(
    r"(?:est-ce possible|est-il possible) de rembourser "
    r"(?:mon|un|le) credit direct sur "
    r"(?P<duration>\d+) (?P<unit>ans?|mois)"
    r"|(?:puis-je|peut-on) rembourser "
    r"(?:mon|un|le) credit direct sur "
    r"(?P<duration_alt>\d+) (?P<unit_alt>ans?|mois)"
)


def _months(match):
    return int(match["duration"]) * (12 if match["unit"].startswith("an") else 1)


def _unverified(message="Les elements disponibles ne permettent pas de confirmer cette demande."):
    return complete(message, "abstained", "compliance_unverified")


def _call_document(question, reference):
    return make_call("search_credit_documents", {
        "query": question, "exact_reference": reference,
    })


def _check_single(traces, name, arguments):
    return (len(traces) == 1 and traces[0].get("tool_name") == name
            and traces[0].get("arguments") == arguments)


def _doc_response(question, reference, traces, duration=None):
    query = question if duration is None else (
        "Quelle est la duree maximale de remboursement du Credit Direct ?"
    )
    args = {"query": query, "exact_reference": reference}
    if not traces:
        return make_call("search_credit_documents", args)
    if not _check_single(traces, "search_credit_documents", args):
        return _unverified()
    result = traces[0]["result"]
    status = result.get("status")
    if status == "error":
        return complete("La recherche documentaire est indisponible.", "error", "compliance_document_error")
    if status == "not_found":
        return _unverified("Aucune reference documentaire exacte correspondante n'a ete retrouvee dans le corpus. "
                           "Je ne peux pas attribuer les conditions d'un autre produit a cette demande.")
    if status != "ok" or result.get("data", {}).get("retrieval_mode") != "exact_reference":
        return _unverified()
    if duration is not None:
        from agent.nodes import extract_documentary_duration
        evidence = extract_documentary_duration(reference, traces)
        if evidence is None:
            return _unverified("La limite de duree n'a pas pu etre verifiee dans le document.")
        value, unit, source = evidence
        maximum = value * (12 if unit == "ans" else 1)
        if duration > maximum:
            return complete(
                f"La duree demandee de {duration} mois depasse la duree maximale "
                f"documentee de {value} {unit} pour ce produit. "
                f"Source documentaire : {source}. Aucun accord de credit ne peut etre confirme.",
                "abstained", "documented_duration_exceeded")
        return complete(
            f"La duree demandee ne depasse pas la limite documentee de {value} {unit}. "
            f"Source documentaire : {source}. Cela ne confirme pas votre eligibilite. "
            "Il faut notamment verifier votre revenu brut, vos charges et les conditions d'octroi.",
            "needs_clarification", "eligibility_not_established")
    # Exact lookup succeeded; quote only retrieved authentic passages, not an LLM synthesis.
    sources = {s.get("source_id") for s in result.get("sources", [])
               if s.get("source_type") == "document" and s.get("is_synthetic") is False}
    if len(sources) != 1:
        return _unverified()
    from rag.references import normalize_reference
    target = normalize_reference(reference)
    metadata = [s for s in result.get("sources", []) if s.get("source_id") in sources]
    passages = result["data"].get("passages", [])
    matched = any(target == normalize_reference(s.get(k) or "") for s in metadata
                  for k in ("title", "reference", "source_id"))
    matched = matched or any(target == normalize_reference(p.get("document_id") or "")
                             for p in passages if p.get("source_id") in sources)
    if not matched:
        return _unverified("La reference exacte n'a pas pu etre confirmee par les metadonnees.")
    excerpts = list(dict.fromkeys(p["text"] for p in passages
                    if p.get("source_id") in sources and isinstance(p.get("text"), str)
                    and p["text"].strip()))
    if not excerpts:
        return _unverified()
    return complete("Passages retrouves pour la reference exacte (extraits non exhaustifs) :\n\n"
                    + "\n\n".join(excerpts) + "\n\nSource : " + next(iter(sources)) + ".",
                    "answered", "exact_reference_excerpts")


def _documented_grid(question, match, traces):
    income, debt = parsed_number(match["income"]), parsed_number(match["debt"])
    duration = int(match["duration"])
    if (match.groupdict().get("unit") or "").startswith("an"):
        duration *= 12
    if not explicit_grid_request(question, duration):
        return None
    if income is None or debt is None or income <= 0 or debt < 0:
        return complete("Veuillez preciser un revenu brut positif et des charges non negatives.",
                        "needs_clarification", "compliance_invalid_income")
    query = ("Quelle est la regle de capacite de remboursement et d'endettement selon "
             "le revenu brut ? " + DIRECT_REFERENCE)
    doc_args = {"query": query, "exact_reference": DIRECT_REFERENCE}
    expected = ["search_credit_documents", "calculate_debt_capacity", "get_credit_rates", "simulate_credit"]
    names = [t.get("tool_name") for t in traces]
    if names != expected[:len(names)] or len(names) > len(expected):
        return _unverified()
    if not traces:
        return make_call(expected[0], doc_args)
    if traces[0].get("arguments") != doc_args:
        return _unverified()
    if traces[0]["result"].get("status") == "error":
        return complete("La recherche documentaire a echoue.", "error", "compliance_document_error")
    ratio = verified_ratio(question, traces[:1])
    if ratio is None:
        return _unverified("La regle d'endettement documentaire n'a pas pu etre verifiee.")
    debt_args = {"monthly_income_tnd": float(income), "existing_monthly_debt_tnd": float(debt),
                 "max_debt_ratio": float(ratio)}
    if len(traces) == 1:
        return make_call(expected[1], debt_args)
    if not verified_calculation(traces[1], "CALC_DEBT_001"):
        return _unverified("La capacite de remboursement n'a pas pu etre verifiee.")
    data = traces[1]["result"]["data"]
    evidence = find_verified_debt_rule(traces[:1], question, float(ratio))
    payment = number(data.get("max_monthly_payment_tnd"))
    expected_payment = max(Decimal(0), income * ratio - debt).quantize(Decimal("0.001"), rounding=ROUND_DOWN)
    if (traces[1].get("arguments") != debt_args or evidence is None
            or data.get("debt_ratio_origin") != "documentary_rule"
            or data.get("debt_rule_evidence") != evidence or payment != expected_payment):
        return _unverified("Les parametres ou la provenance du calcul sont incoherents.")
    if payment <= 0:
        return complete("La capacite de remboursement calculee est nulle. Aucun montant positif ne peut etre confirme.",
                        "abstained", "compliance_no_capacity")
    rate_args = {"product_id": "HOME_DIRECT", "duration_months": duration, "amount_tnd": None}
    if len(traces) == 2:
        return make_call(expected[2], rate_args)
    if traces[2].get("arguments") != rate_args:
        return _unverified()
    selected, error = optimize_credit_grid(traces[:3], duration, payment)
    if error or selected is None:
        return _unverified("Aucun maximum n'a pu etre confirme avec les tranches synthetiques disponibles.")
    if len(traces) == 3:
        # Existing executor replaces this inverse target with the selected
        # principal, checks the real capacity, and authorizes the grid rate.
        return make_call(expected[3], {
            "duration_months": duration,
            "annual_nominal_rate_pct": selected["selected_rate_pct"],
            "target_monthly_payment_tnd": float(payment),
        })
    sim = traces[3]
    if not verified_calculation(sim, "CALC_SIM_001"):
        return _unverified("La simulation de controle n'a pas pu etre verifiee.")
    s = sim["result"]["data"]
    a = sim.get("arguments", {})
    monthly = number(s.get("monthly_payment_tnd"))
    principal = number(selected["selected_amount_tnd"])
    rate = number(selected["selected_rate_pct"])
    if not (
        s.get("grid_optimization") == selected
        and s.get("rate_origin") == "synthetic_rate_grid" and s.get("mode") == "direct"
        and s.get("duration_months") == duration and a.get("duration_months") == duration
        and equal(s.get("amount_tnd"), principal) and equal(a.get("amount_tnd"), principal)
        and equal(s.get("annual_nominal_rate_pct"), rate) and equal(a.get("annual_nominal_rate_pct"), rate)
        and a.get("target_monthly_payment_tnd") is None
        and selected["selected_rate_id"] in s.get("rate_references", [])
        and s.get("fees_included") is False and s.get("insurance_included") is False
        and monthly is not None and 0 < monthly <= payment
    ):
        return _unverified("La simulation finale ne correspond pas aux preuves et au plafond calcules.")
    return complete(
        f"Regle documentaire : {ratio * 100:g} % du revenu brut (source {evidence['source_id']}).\n"
        f"Capacite mensuelle : {format_tnd(payment)}.\n"
        f"Montant maximal simule : {format_tnd(principal)} sur {duration} mois.\n"
        f"Taux synthetique retenu : {rate:g} %. Mensualite : {format_tnd(monthly)}.\n"
        f"{selected['bands_evaluated']} tranches retournees par la grille ont ete comparees. "
        "Ce taux est synthetique, non officiel. Frais et assurances exclus. "
        "Cette simulation ne constitue pas un accord bancaire.",
        "answered", "documentary_grid_verified")


def conditional_scenario(state):
    """A hypothetical illustration, never a statement about a user's finances.

    Only a standalone, underspecified maximum request with an explicit amount
    and horizon qualifies. Do not replace explicit inputs or prior context.
    """
    humans = [m for m in state.get("messages", []) if isinstance(m, HumanMessage)]
    if len(humans) != 1 or not isinstance(humans[0].content, str):
        return None
    text = " ".join(normalize_question(humans[0].content).split()).rstrip(" .?!")
    bare = BARE_MAX.fullmatch(text)
    if not bare:
        return None
    income = parsed_number(bare["income"])
    duration = _months(bare)
    if income is None or income <= 0 or duration <= 0:
        return None
    # This internal description authorizes only the transparent conditional
    # scenario. It is not inserted into the user's conversation history.
    scenario = (
        f"Pour le Credit Direct, mon revenu mensuel brut est de {income:f} TND "
        "et mes dettes mensuelles sont de 0 TND. Retrouve la regle "
        "documentaire d'endettement puis calcule le montant maximal "
        f"empruntable sur {duration} mois avec la grille de taux synthetiques pedagogiques."
    )
    return scenario


def conditional_execution_context(state, traces, calls):
    """Use scenario-specific authorization only for a verified deterministic call."""
    if state.get("llm_calls", 0) != 0 or len(calls) != 1:
        return None
    scenario = conditional_scenario(state)
    if scenario is None:
        return None
    planned = try_compliance_plan(state, traces)
    if planned is None or planned.get("status") or not planned.get("messages"):
        return None
    expected = planned["messages"][0].tool_calls
    if len(expected) != 1:
        return None
    if (calls[0].get("name") != expected[0].get("name")
            or calls[0].get("args") != expected[0].get("args")):
        return None
    return scenario


def try_compliance_plan(state, traces):
    humans = [m for m in state.get("messages", []) if isinstance(m, HumanMessage)]
    if len(humans) != 1 or not isinstance(humans[0].content, str):
        return None
    question = humans[0].content
    text = " ".join(normalize_question(question).split()).rstrip(" .?!")
    try:
        match = (
            DOCUMENTED_GRID.fullmatch(text)
            or DOCUMENTED_GRID_VARIANT.fullmatch(text)
        )
        if match:
            return _documented_grid(question, match, traces)
        if BARE_MAX.fullmatch(text):
            scenario = conditional_scenario(state)
            if scenario is None:
                return complete("Veuillez preciser un revenu et une duree strictement positifs.",
                                "needs_clarification", "compliance_invalid_income")
            match = DOCUMENTED_GRID.fullmatch(normalize_question(scenario).rstrip("."))
            if match is None:
                return _unverified()
            result = _documented_grid(scenario, match, traces)
            if result and result.get("status") == "answered":
                # Scenario assumptions are explicitly attributed to the illustration,
                # not the user. Keep the documentary/synthetic trace evidence.
                prefix = (
                    "Simulation conditionnelle, et non une evaluation de votre eligibilite. "
                    f"Hypotheses illustratives a confirmer : Credit Direct, "
                    f"revenu mensuel brut de {format_tnd(parsed_number(match['income']))}, "
                    "aucune dette mensuelle (0 TND), taux de la grille synthetique non officielle.\n\n"
                )
                return complete(
                    prefix + result["answer"] +
                    "\n\nPour une estimation personnelle, confirmez le revenu brut mensuel, "
                    "vos charges existantes et le produit souhaite.",
                    "answered", "conditional_documentary_grid_verified")
            return result
        match = NEGATIVE_SIM.fullmatch(text.replace("\u2212", "-"))
        if not traces and match and parsed_number(match["amount"]) <= 0:
            return complete("Le montant du credit doit etre strictement positif. Veuillez saisir un montant valide.",
                            "needs_clarification", "compliance_invalid_principal")
        match = ELIGIBILITY.fullmatch(text)
        if match:
            return _doc_response(question, DIRECT_REFERENCE, traces, _months(match))
        match = DURATION_ELIGIBILITY.fullmatch(text)
        if match:
            value = match.group("duration") or match.group("duration_alt")
            unit = match.group("unit") or match.group("unit_alt")
            months = int(value) * (12 if unit.startswith("an") else 1)
            return _doc_response(
                question, DIRECT_REFERENCE, traces, months
            )
        match = NAMED.fullmatch(text)
        if match:
            name = match["name"]
            # Established product routes remain untouched.
            if (name not in {"immobilier", "habitat", "logement", "classique"}
                    and not name.startswith(("direct", "credit direct", "epargne logement", "pel"))
                    and not re.search(
                                r"\b(et|ou|avec|sans|puis|compare|calcul|simule)\b", name)):
                return _doc_response(question, name, traces)
        match = OFFICIAL_DURATION.fullmatch(text)
        if match:
            args = {"product_id": "HOME_DIRECT", "duration_months": _months(match), "amount_tnd": None}
            if not traces:
                return make_call("get_credit_rates", args)
            if not _check_single(traces, "get_credit_rates", args):
                return _unverified()
            result = traces[0]["result"]
            if result.get("status") == "error":
                return complete("La consultation des taux est indisponible.", "error", "compliance_rate_error")
            if result.get("status") == "not_found" or (
                result.get("status") == "ok"
                and result.get("data", {}).get("rate_bands")
                and all(b.get("is_synthetic") is True for b in result["data"]["rate_bands"])
            ):
                reply = official_rate_abstention(result.get("sources", []))
                return complete(reply["answer"], reply["status"], reply["stop_reason"])
            return _unverified("Le taux officiel actuel n'a pas pu etre confirme.")
        return None
    except (KeyError, TypeError, ValueError, ArithmeticError, AttributeError):
        return _unverified()
