import json
import time

from concurrent.futures import ThreadPoolExecutor

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from agent.prompts import SYSTEM_PROMPT
from agent.assumptions import has_explicit_debt_assumption
from agent.workflow import (
    is_maximum_credit_request,
    mentions_debt_capacity,
    get_available_payment,
)
from tools.registry import execute_tool
from agent.e2e_policy import (
    explicit_grid_request,
    candidate_lookup_attempted,
)
from agent.rate_policy import explicit_annual_rates
from agent.assumptions import normalize_question
from agent.documentary_policy import documentary_route
from agent.grid_optimizer import (
    optimize_credit_grid,
    user_payment_matches,
    attach_grid_result,
)
from agent.debt_policy import find_verified_debt_rule
from agent.rate_policy import (
    authorize_simulation_rate,
    apply_rate_provenance,
)


FINAL_STATUSES = {
    "answered",
    "abstained",
    "needs_clarification",
    "refused",
    "error",
}


def failure(message, reason, status="error"):

    return {
        "answer": message,
        "status": status,
        "stop_reason": reason,
    }


def documentary_duration_reference(question):
    """Identify unambiguous general documentary duration questions."""

    import re

    text = normalize_question(question)

    # Never replace a personal simulation or composite workflow.
    if re.search(
        r"\b(simul\w*|calcul\w*|mensualit\w*|revenu\w*|"
        r"dette\w*|montant\w*|capacite|emprunter|"
        r"suppos\w*)\b",
        text,
    ):
        return None

    if not re.search(
        r"\bduree(?:\s+de\s+remboursement)?\s+maximale\b"
        r"|\bduree\s+maximum\b"
        r"|\bmaximum\s+de\s+remboursement\b",
        text,
    ):
        return None

    if re.search(r"\bcredit direct\b", text):
        if re.search(
            r"\b(pel|epargne logement|hilma|ou|et)\b",
            text,
        ):
            return None

        return "Le Credit Direct"

    if re.search(
        r"\bpel classique\b"
        r"|\bcredit d'epargne logement classique\b",
        text,
    ):
        if re.search(r"\b(hilma|ou|et)\b", text):
            return None

        return "Le Credit d'Epargne Logement Classique"

    return None


def extract_documentary_duration(reference, traces):
    """Extract an explicit maximum repayment duration from real evidence."""

    import re

    expected_sources = {
        "Le Credit Direct": "SRC001",
        "Le Credit d'Epargne Logement Classique": "SRC002",
    }

    source_id = expected_sources.get(reference)

    if source_id is None:
        return None

    patterns = (
        r"remboursable sur une periode pouvant atteindre "
        r"(\d+)\s*(ans?|mois)\b",

        r"duree de remboursement(?: confortable)? "
        r"(?:pouvant aller jusqu'a|pouvant atteindre|"
        r"allant jusqu'a|jusqu'a) "
        r"(\d+)\s*(ans?|mois)\b",

        r"duree maximale de remboursement "
        r"(?:de|est de) "
        r"(\d+)\s*(ans?|mois)\b",
    )

    values = {}

    for trace in traces:
        if trace.get("tool_name") != "search_credit_documents":
            continue

        arguments = trace.get("arguments", {})

        if arguments.get("exact_reference") != reference:
            continue

        result = trace.get("result", {})

        if result.get("status") != "ok":
            continue

        data = result.get("data", {})

        if data.get("retrieval_mode") != "exact_reference":
            continue

        verified_sources = [
            item
            for item in result.get("sources", [])
            if item.get("source_id") == source_id
            and item.get("source_type") == "document"
            and item.get("is_synthetic") is False
        ]

        if not verified_sources:
            continue

        for passage in data.get("passages", []):
            if passage.get("source_id") != source_id:
                continue

            text = normalize_question(passage.get("text", ""))
            text = " ".join(text.split())

            for pattern in patterns:
                for match in re.finditer(pattern, text):
                    number = int(match.group(1))
                    unit = match.group(2)

                    if number <= 0:
                        continue

                    months = (
                        number * 12
                        if unit in ("an", "ans")
                        else number
                    )

                    values[months] = (
                        number,
                        "ans" if unit in ("an", "ans") else "mois",
                        source_id,
                    )

    # Conflicting or missing evidence must not produce a factual answer.
    if len(values) != 1:
        return None

    return next(iter(values.values()))



def simple_conversation_answer(question):
    import re

    text = normalize_question(question)
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()

    greeting = r"(?:bonjour|bonsoir|salut|hello|hi)"
    closing = r"(?:bonne journee|bonne soiree|au revoir|a bientot)"

    introduction = (
        "Bonjour ! Je suis CreditAI, votre conseiller "
        "pour le credit immobilier et l'epargne logement. "
        "Je peux rechercher les conditions documentaires, calculer "
        "votre capacite de remboursement et simuler un financement. "
        "Les simulations restent indicatives."
    )

    if re.fullmatch(greeting, text):
        return introduction

    if re.fullmatch(
        r"(?:merci(?: beaucoup)?"
        r"(?: pour (?:votre|ton) aide)?"
        r"(?: " + closing + r")?|"
        + closing + r")",
        text,
    ):
        return (
            "Avec plaisir ! N'hesitez pas a revenir pour vos "
            "questions sur le credit immobilier."
        )

    capability = (
        r"(?:" + greeting + r" )?"
        r"(?:"
        r"que (?:pouvez vous|peux tu) faire"
        r"|comment (?:pouvez vous|peux tu) m aider"
        r"(?: (?:dans|pour) mon projet immobilier)?"
        r"|quelles sont vos (?:fonctionnalites|capacites)"
        r")"
    )

    if re.fullmatch(capability, text):
        return introduction

    return None


def make_llm_node(model, settings, *, fast_conversation=False):

    def llm_node(state):

        count = state.get("llm_calls", 0)

        if count >= settings.max_llm_calls:

            return failure(
                "Limite de raisonnement atteinte.",
                "llm_budget_exhausted",
            )

        try:

            prompt = SYSTEM_PROMPT
            traces = state.get("tool_calls", [])

            successful_rates = [
                trace
                for trace in traces
                if trace.get("tool_name") == "get_credit_rates"
                and trace.get("result", {}).get("status") == "ok"
            ]

            simulation_done = any(
                trace.get("tool_name") == "simulate_credit"
                and trace.get("result", {}).get("status") == "ok"
                for trace in traces
            )

            if successful_rates and not simulation_done:

                latest_rate = successful_rates[-1]
                data = latest_rate["result"].get("data", {})
                bands = data.get("rate_bands", [])

                if (
                    data.get("mode") == "single_rate"
                    and len(bands) == 1
                ):

                    prompt += (
                        "\nWORKFLOW CONTINUATION:\n"
                        "A rate lookup has succeeded.\n"
                        "If the user requested a credit simulation "
                        "or monthly payment, you must now call "
                        "simulate_credit when its parameters are "
                        "available.\n"
                        "Use the actual annual_nominal_rate_pct "
                        "returned in rate_bands[0].\n"
                        "Reuse the actual requested amount and duration.\n"
                        "Do not write that you will call the tool. "
                        "Generate the tool call.\n"
                        "If the user requested only a rate, answer "
                        "without running an unnecessary simulation.\n"
                        "Never invent missing parameters."
                    )

            question = next(
                (
                    message.content
                    for message in reversed(state["messages"])
                    if isinstance(message, HumanMessage)
                ),
                "",
            )

            if (
                fast_conversation
                and count == 0
                and not traces
                and state.get("messages")
                and isinstance(state["messages"][-1], HumanMessage)
            ):
                reply = simple_conversation_answer(question)

                if reply is not None:
                    return {
                        "messages": [AIMessage(content=reply)],
                        "answer": reply,
                        "status": "answered",
                        "stop_reason": "simple_conversation",
                        "llm_calls": count,
                    }

            if fast_conversation and count == 0:
                from agent.compliance_policy import try_compliance_plan
                compliance = try_compliance_plan(state, traces)
                if compliance is not None:
                    return compliance

                from agent.sequential_policy import try_sequential_plan
                planned = try_sequential_plan(state, traces)
                if planned is None:
                    from agent.parallel_policy import try_parallel_plan
                    planned = try_parallel_plan(state, traces)
                if planned is None:
                    from agent.memory_policy import try_memory_plan
                    planned = try_memory_plan(state, traces)
                if planned is None:
                    from agent.savings_policy import try_savings_plan
                    planned = try_savings_plan(state, traces)
                if planned is None:
                    from agent.direct_assumption_policy import try_direct_assumption_plan
                    planned = try_direct_assumption_plan(state, traces)
                if planned is not None:
                    return planned

            if fast_conversation:
                from agent.synthetic_direct_policy import try_synthetic_direct_plan
                synthetic_plan = try_synthetic_direct_plan(state, traces)
                if synthetic_plan is not None:
                    return synthetic_plan

            reference = documentary_duration_reference(question)

            if reference is not None:
                documentary_traces = [
                    trace
                    for trace in traces
                    if trace.get("tool_name")
                    == "search_credit_documents"
                ]

                # Use the existing LangGraph tool execution node.
                # No additional LLM call is needed to select this tool.
                if not traces:
                    from uuid import uuid4

                    return {
                        "messages": [
                            AIMessage(
                                content="",
                                tool_calls=[
                                    {
                                        "name": "search_credit_documents",
                                        "args": {
                                            "query": question,
                                            "exact_reference": reference,
                                        },
                                        "id": uuid4().hex,
                                        "type": "tool_call",
                                    }
                                ],
                            )
                        ],
                        "llm_calls": count,
                    }

                if documentary_traces:
                    evidence = extract_documentary_duration(
                        reference,
                        documentary_traces,
                    )

                    if evidence is None:
                        statuses = [
                            trace.get("result", {}).get("status")
                            for trace in documentary_traces
                        ]

                        return {
                            "answer": (
                                "La duree maximale ne peut pas etre "
                                "etablie a partir des passages disponibles."
                            ),
                            "status": (
                                "error"
                                if "error" in statuses
                                and "ok" not in statuses
                                else "abstained"
                            ),
                            "stop_reason": "maximum_duration_unverified",
                        }

                    number, unit, source_id = evidence

                    return {
                        "answer": (
                            f"Selon le document {reference}, "
                            "la duree maximale de remboursement "
                            f"peut atteindre {number} {unit}. "
                            f"Source documentaire : {source_id}."
                        ),
                        "status": "answered",
                        "stop_reason": "documentary_duration_grounded",
                    }


            route = documentary_route(question)

            if route is not None:
                route_kind, route_reference = route

                if (
                    count == 0
                    and not traces
                    and state.get("messages")
                    and isinstance(
                        state["messages"][-1],
                        HumanMessage,
                    )
                ):
                    from uuid import uuid4

                    return {
                        "messages": [
                            AIMessage(
                                content="",
                                tool_calls=[
                                    {
                                        "name": "search_credit_documents",
                                        "args": {
                                            "query": question,
                                            "exact_reference": route_reference,
                                        },
                                        "id": uuid4().hex,
                                        "type": "tool_call",
                                    }
                                ],
                            )
                        ],
                        "llm_calls": count,
                    }

                documentary_traces = [
                    trace
                    for trace in traces
                    if trace.get("tool_name")
                    == "search_credit_documents"
                ]

                if documentary_traces:
                    if route_kind == "documentary":
                        prompt += (
                            "\nDOCUMENTARY WORKFLOW:\n"
                            "The user requests information from bank "
                            "documents, not a personal calculation.\n"
                            "Use only the retrieved documentary evidence.\n"
                            "Do not request income, amount, interest rate "
                            "or duration unless genuinely indispensable.\n"
                            "Do not transform the question into a simulation.\n"
                            "Cite actual source IDs.\n"
                            "If the requested fact is not supported, say "
                            "that the consulted documents do not establish "
                            "it. Do not invent a value or a bank guarantee.\n"
                            "Do not repeat an identical document lookup."
                        )

                    elif route_kind == "debt_prerequisite":
                        prompt += (
                            "\nDOCUMENTARY DEBT WORKFLOW:\n"
                            "The user explicitly requested the documented "
                            "debt rule before calculating capacity.\n"
                            "Use the ratio only when supported by the "
                            "retrieved document for the requested product.\n"
                            "If gross income, existing debt and the rule "
                            "are established, call calculate_debt_capacity "
                            "using those values and the documented ratio.\n"
                            "Do not substitute an unsupported assumption.\n"
                            "If evidence is absent, explain the limitation."
                        )

            payment = get_available_payment(traces)

            if (
                is_maximum_credit_request(question)
                and payment is not None
                and not simulation_done
            ):
                prompt += (
                    "\nWORKFLOW CONTINUATION: "
                    "Debt capacity calculated successfully. "
                    f"Available monthly payment: {payment} TND. "
                    "Continue with inverse simulate_credit using "
                    "this actual payment when rate and duration "
                    "are available. Do not stop after capacity alone."
                )

            answer = model.invoke(
                [SystemMessage(content=prompt)]
                + state["messages"]
            )

            if not isinstance(answer, AIMessage):
                raise TypeError("Invalid model response.")

            return {
                "messages": [answer],
                "llm_calls": count + 1,
            }

        except Exception:

            result = failure(
                "Le modele local n'a pas pu traiter la demande.",
                "llm_failure",
            )

            result["llm_calls"] = count + 1

            return result

    return llm_node


def call_key(name, arguments):

    return json.dumps(
        [name, arguments],
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    )


def merge_sources(existing, new):

    result = list(existing)

    seen = {
        (
            item.get("source_id"),
            item.get("reference"),
            item.get("page"),
        )
        for item in result
    }

    for item in new:

        key = (
            item.get("source_id"),
            item.get("reference"),
            item.get("page"),
        )

        if key not in seen:
            result.append(item)
            seen.add(key)

    return result


def has_verified_debt_rule(
    previous_traces,
    question,
    requested_ratio,
):
    return find_verified_debt_rule(
        previous_traces,
        question,
        requested_ratio,
    ) is not None


def make_tools_node(settings, executor=execute_tool):

    def run_one(
        call,
        blocked_reason=None,
        user_assumption=False,
        rate_authorization=None,
        documentary_rule=None,
        grid_selection=None,
    ):

        start = time.perf_counter()

        name = call["name"]
        arguments = call["args"]

        if blocked_reason is not None:

            messages = {
                "debt_ratio_not_verified": (
                    "A verified documentary rule or an explicit "
                    "user debt ratio assumption is required."
                ),
                "rate_grid_required": (
                    "A complete set of applicable synthetic rate "
                    "bands is required to determine a grid maximum."
                ),
                "rate_grid_no_feasible": (
                    "No amount in the retrieved synthetic grid "
                    "fits the supplied monthly payment ceiling."
                ),
                "rate_not_verified": (
                    "The requested annual rate is not supported by "
                    "a matching user assumption or authorized rate source."
                ),
                "capacity_required": (
                    "A unique successful debt capacity calculation "
                    "is required before inverse simulation."
                ),
                "capacity_inverse_required": (
                    "Maximum borrowing calculations require "
                    "inverse simulation, not a supplied principal."
                ),
            }

            result = {
                "status": "needs_clarification",
                "data": {},
                "sources": [],
                "message": (
                    blocked_reason + ": "
                    + messages.get(blocked_reason, "Missing prerequisite.")
                ),
            }

        else:

            try:

                result = executor(name, arguments)

                if not isinstance(result, dict):
                    raise TypeError("Invalid tool result.")

                json.dumps(
                    result,
                    ensure_ascii=False,
                    allow_nan=False,
                )

            except Exception:

                result = {
                    "status": "error",
                    "data": {},
                    "sources": [],
                    "message": "Tool execution failed.",
                }

        if (
            user_assumption
            and result.get("status") == "ok"
            and isinstance(result.get("data"), dict)
        ):
            result["data"]["debt_ratio_origin"] = "user_assumption"

            result["message"] += (
                " Debt ratio supplied by the user as a simulation "
                "assumption, not a verified bank condition."
            )

        if (
            documentary_rule is not None
            and result.get("status") == "ok"
            and isinstance(result.get("data"), dict)
        ):
            result["data"]["debt_ratio_origin"] = "documentary_rule"
            result["data"]["debt_rule_evidence"] = documentary_rule

        if rate_authorization is not None:
            result = apply_rate_provenance(
                result,
                rate_authorization,
            )

        if grid_selection is not None:
            result = attach_grid_result(
                result,
                grid_selection,
            )

        content = json.dumps(
            result,
            ensure_ascii=False,
            allow_nan=False,
        )

        elapsed = (time.perf_counter() - start) * 1000

        trace = {
            "tool_name": name,
            "arguments": arguments,
            "result": result,
            "latency_ms": round(elapsed, 3),
        }

        message = ToolMessage(
            content=content,
            tool_call_id=call["id"],
            name=name,
        )

        return message, trace

    def tools_node(state):

        calls = state["messages"][-1].tool_calls
        previous = state.get("tool_calls", [])

        def reject_batch(reason):

            messages = [
                ToolMessage(
                    content=json.dumps({
                        "status": "error",
                        "data": {},
                        "sources": [],
                        "message": reason,
                    }),
                    tool_call_id=call["id"],
                    name=call["name"],
                )
                for call in calls
            ]

            return {
                "messages": messages,
                **failure(
                    "Execution interrompue pour eviter une boucle.",
                    reason,
                ),
            }

        if len(previous) + len(calls) > settings.max_tool_calls:
            return reject_batch("tool_budget_exhausted")

        if len(calls) > settings.max_parallel_tools:
            return reject_batch("parallel_budget_exceeded")

        try:

            keys = {
                call_key(
                    trace["tool_name"],
                    trace["arguments"],
                )
                for trace in previous
            }

            for call in calls:

                key = call_key(call["name"], call["args"])

                if key in keys:
                    return reject_batch("repeated_tool_call")

                keys.add(key)

        except (TypeError, ValueError, KeyError):
            return reject_batch("invalid_tool_call")

        question = next(
            (
                message.content
                for message in reversed(state["messages"])
                if isinstance(message, HumanMessage)
            ),
            "",
        )

        # The planner can offer a conditional illustration for an underspecified
        # request. Authorize only its exact deterministic next call; never treat
        # generated assumptions as actual conversation facts or user assumptions.
        from agent.compliance_policy import conditional_execution_context
        scenario = conditional_execution_context(state, previous, calls)
        if scenario is not None:
            question = scenario

        current_names = {call["name"] for call in calls}

        capacity_workflow = (
            is_maximum_credit_request(question)
            and (
                mentions_debt_capacity(question)
                or "calculate_debt_capacity" in current_names
                or any(
                    trace.get("tool_name") == "calculate_debt_capacity"
                    for trace in previous
                )
            )
        )

        simulation_calls = [
            call for call in calls
            if call["name"] == "simulate_credit"
        ]

        auto_grid = (
            len(simulation_calls) == 1
            and explicit_grid_request(
                question,
                simulation_calls[0]["args"].get(
                    "duration_months"
                ),
            )
        )

        def execute_call(call, available_traces):
            blocked_reason = None
            user_assumption = False
            rate_authorization = None
            documentary_rule = None
            grid_selection = None

            if call["name"] == "calculate_debt_capacity":

                user_assumption = has_explicit_debt_assumption(
                    question,
                    call["args"].get("max_debt_ratio"),
                )

                if not user_assumption:
                    from agent.memory_policy import contextual_debt_authorized
                    user_assumption = contextual_debt_authorized(
                        state, call['args']
                    )

                if not user_assumption:

                    requested_ratio = call["args"].get(
                        "max_debt_ratio"
                    )

                    if not has_verified_debt_rule(
                        available_traces,
                        question,
                        requested_ratio,
                    ):
                        blocked_reason = "debt_ratio_not_verified"

                    else:
                        documentary_rule = find_verified_debt_rule(
                            available_traces,
                            question,
                            requested_ratio,
                        )

            elif call["name"] == "simulate_credit" and capacity_workflow:

                payment = get_available_payment(available_traces)

                if payment is None:
                    blocked_reason = "capacity_required"

                elif call["args"].get("amount_tnd") is not None:
                    blocked_reason = "capacity_inverse_required"

                else:
                    # The executor receives the actual calculated
                    # capacity, not the model's guessed value.
                    call = {
                        **call,
                        "args": {
                            **call["args"],
                            "target_monthly_payment_tnd": payment,
                        },
                    }

            if (
                call["name"] == "simulate_credit"
                and blocked_reason is None
            ):
                text = normalize_question(question)

                is_pel = (
                    "pel" in text.split()
                    or "epargne logement" in text
                    or "home_savings" in text
                )

                needs_grid_maximum = (
                    is_maximum_credit_request(question)
                    and not explicit_annual_rates(question)
                    and not is_pel
                )

                if needs_grid_maximum:

                    target = call["args"].get(
                        "target_monthly_payment_tnd"
                    )

                    if (
                        target is None
                        or (
                            not capacity_workflow
                            and not user_payment_matches(
                                question,
                                target,
                            )
                        )
                    ):
                        blocked_reason = "capacity_required"

                    else:
                        grid_selection, reason = optimize_credit_grid(
                            available_traces,
                            call["args"].get("duration_months"),
                            target,
                        )

                        if reason is not None:
                            blocked_reason = reason

                        else:
                            call = {
                                **call,
                                "args": {
                                    **call["args"],
                                    "amount_tnd": grid_selection[
                                        "selected_amount_tnd"
                                    ],
                                    "target_monthly_payment_tnd": None,
                                    "annual_nominal_rate_pct": grid_selection[
                                        "selected_rate_pct"
                                    ],
                                },
                            }

                if blocked_reason is None:

                    rate_authorization = authorize_simulation_rate(
                        question,
                        call["args"],
                        available_traces,
                    )

                    if rate_authorization is None:
                        blocked_reason = "rate_not_verified"

            return run_one(
                call,
                blocked_reason=blocked_reason,
                user_assumption=user_assumption,
                rate_authorization=rate_authorization,
                documentary_rule=documentary_rule,
                grid_selection=grid_selection,
            )

        dependent_batch = (
            "simulate_credit" in current_names
            and (
                bool(
                    current_names.intersection({
                        "get_credit_rates",
                        "get_savings_plans",
                    })
                )
                or (
                    capacity_workflow
                    and "calculate_debt_capacity" in current_names
                )
            )
        )

        documentary_dependency = (
            "search_credit_documents" in current_names
            and "calculate_debt_capacity" in current_names
        )

        if dependent_batch or documentary_dependency or auto_grid:

            ordered_calls = sorted(
                calls,
                key=lambda call: {
                    "search_credit_documents": -1,
                    "get_credit_rates": 0,
                    "get_savings_plans": 0,
                    "calculate_debt_capacity": 1,
                    "simulate_credit": 2,
                }.get(call["name"], 1),
            )

            available_traces = list(previous)
            outputs = []

            for call in ordered_calls:

                if (
                    auto_grid
                    and call["name"] == "simulate_credit"
                    and call["args"].get("amount_tnd") is None
                ):
                    duration = call["args"].get("duration_months")

                    if capacity_workflow:
                        payment = get_available_payment(
                            available_traces
                        )
                        payment_available = payment is not None
                    else:
                        payment = call["args"].get(
                            "target_monthly_payment_tnd"
                        )
                        payment_available = (
                            payment is not None
                            and user_payment_matches(
                                question,
                                payment,
                            )
                        )

                    budget_available = (
                        len(previous) + len(calls) + 1
                        <= settings.max_tool_calls
                    )

                    if (
                        payment_available
                        and budget_available
                        and not candidate_lookup_attempted(
                            available_traces,
                            duration,
                        )
                    ):
                        prerequisite = {
                            "name": "get_credit_rates",
                            "args": {
                                "product_id": "HOME_DIRECT",
                                "duration_months": duration,
                                "amount_tnd": None,
                            },
                            "id": "internal-grid-prerequisite",
                        }

                        _, grid_trace = run_one(prerequisite)

                        grid_trace["execution_origin"] = (
                            "deterministic_prerequisite"
                        )

                        available_traces.append(grid_trace)

                        # Record the real internal execution without
                        # introducing an unmatched LLM tool message.
                        outputs.append((None, grid_trace))

                message, trace = execute_call(
                    call,
                    available_traces,
                )
                available_traces.append(trace)
                outputs.append((message, trace))

        elif len(calls) == 1:
            outputs = [execute_call(calls[0], previous)]

        else:
            with ThreadPoolExecutor(
                max_workers=settings.max_parallel_tools
            ) as pool:
                outputs = list(
                    pool.map(
                        lambda call: execute_call(call, previous),
                        calls,
                    )
                )

        messages = []
        traces = list(previous)
        sources = list(state.get("sources", []))

        for message, trace in outputs:

            if message is not None:
                messages.append(message)

            traces.append(trace)

            sources = merge_sources(
                sources,
                trace["result"].get("sources", []),
            )

        return {
            "messages": messages,
            "tool_calls": traces,
            "sources": sources,
        }

    return tools_node


def finalize_node(state):

    if state.get("status") in FINAL_STATUSES:
        return {}

    last = state["messages"][-1]
    content = last.content

    if not isinstance(content, str):

        return failure(
            "Format de reponse non pris en charge.",
            "invalid_final_response",
        )

    content = content.strip()

    for status in FINAL_STATUSES:

        marker = f"[{status}]"

        if content.startswith(marker):

            answer = content[len(marker):].strip()

            if answer:

                return {
                    "answer": answer,
                    "status": status,
                    "stop_reason": "completed",
                }

    return failure(
        "Le modele n'a pas fourni une reponse finale valide.",
        "missing_final_status",
    )
