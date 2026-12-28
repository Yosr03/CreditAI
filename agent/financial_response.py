from agent.assumptions import normalize_question
from agent.documentary_policy import is_pure_documentary_request
from agent.rate_policy import number
from agent.workflow import is_maximum_credit_request


def format_tnd(value):

    amount = number(value)

    if amount is None:
        raise ValueError("Invalid financial amount.")

    return (
        f"{amount:,.3f}"
        .replace(",", " ")
        .replace(".", ",")
        + " TND"
    )


def identify_financial_intent(question):

    if is_pure_documentary_request(question):
        return None

    text = normalize_question(question)

    if is_maximum_credit_request(question):
        return "maximum_principal"

    calculation = any(
        marker in text
        for marker in (
            "calcule",
            "calculer",
            "combien",
            "quelle est",
            "quel est",
        )
    )

    capacity = (
        "capacite" in text
        and (
            "remboursement" in text
            or "endettement" in text
        )
    )

    if capacity and calculation:
        return "debt_capacity"

    simulation = (
        "simule" in text
        or "simuler" in text
        or (calculation and "mensualite" in text)
    )

    if simulation and any(
        marker in text
        for marker in (
            "credit",
            "pret",
            "mensualite",
            "tnd",
        )
    ):
        return "credit_simulation"

    return None


def successful_results(traces, name):

    return [
        trace["result"]["data"]
        for trace in traces
        if trace.get("tool_name") == name
        and trace.get("result", {}).get("status") == "ok"
        and isinstance(
            trace.get("result", {}).get("data"), dict
        )
    ]


def missing_result():

    return {
        "status": "error",
        "stop_reason": "required_financial_result_missing",
        "answer": (
            "Le calcul demande n'a pas ete finalise par les outils "
            "financiers. Aucun resultat ne peut etre confirme."
        ),
    }


def render_grounded_financial_answer(question, traces):

    intent = identify_financial_intent(question)

    if intent is None:
        return None

    debts = successful_results(
        traces,
        "calculate_debt_capacity",
    )

    simulations = successful_results(
        traces,
        "simulate_credit",
    )

    if intent == "debt_capacity" and not debts:
        return missing_result()

    if (
        intent in (
            "maximum_principal",
            "credit_simulation",
        )
        and not simulations
    ):
        return missing_result()

    # Preserve combined documentary questions.
    # Their semantic validation belongs to the reliability pipeline.
    text = normalize_question(question)

    if any(
        marker in text
        for marker in (
            "quels documents",
            "documents necessaires",
            "conditions d'acces",
            "quelles conditions",
            "et quelles",
            "et quels",
            "compare",
            "comparer",
        )
    ):
        return None

    try:

        if intent == "debt_capacity":

            if len(debts) != 1 or simulations:
                return None

            data = debts[0]

            if data.get("debt_ratio_origin") not in {
                "user_assumption",
                "documentary_rule",
            }:
                return missing_result()

            answer = (
                "Capacite mensuelle de remboursement disponible : "
                + format_tnd(data["max_monthly_payment_tnd"])
                + ". Plafond total des charges mensuelles "
                "dans ce calcul : "
                + format_tnd(data["max_total_monthly_debt_tnd"])
                + ". Charges mensuelles existantes : "
                + format_tnd(data["existing_monthly_debt_tnd"])
                + ". Ce calcul ne constitue pas une decision "
                "d'octroi de credit."
            )

        else:

            if len(simulations) != 1:
                return None

            data = simulations[0]

            # Preserve the dedicated deterministic grid renderer.
            if data.get("grid_optimization", {}).get(
                "complete"
            ) is True:
                return None

            if data.get("rate_origin") not in {
                "user_assumption",
                "synthetic_rate_grid",
                "documented_savings_plan",
            }:
                return missing_result()

            if (
                intent == "maximum_principal"
                and data.get("mode") != "inverse"
            ):
                return missing_result()

            if data.get("mode") == "inverse":
                label = "Capital maximal simule"
            elif data.get("mode") == "direct":
                label = "Montant du credit simule"
            else:
                return missing_result()

            answer = (
                label + " : "
                + format_tnd(data["amount_tnd"])
                + ". Mensualite simulee : "
                + format_tnd(data["monthly_payment_tnd"])
                + ". Duree : "
                + str(data["duration_months"])
                + " mois. Taux annuel nominal utilise : "
                + str(data["annual_nominal_rate_pct"])
                + " %. Interets totaux : "
                + format_tnd(data["total_interest_tnd"])
                + ". Remboursement total : "
                + format_tnd(data["total_repayment_tnd"])
                + ". Frais et assurances exclus. "
                "Ce resultat ne constitue pas une "
                "autorisation bancaire."
            )

            if len(debts) == 1:
                answer += (
                    " Capacite mensuelle utilisee dans ce calcul : "
                    + format_tnd(
                        debts[0]["max_monthly_payment_tnd"]
                    )
                    + "."
                )

        return {
            "answer": answer,
            "status": "answered",
            "stop_reason": "grounded_financial_response",
        }

    except (KeyError, ValueError, TypeError):
        return missing_result()
