import json
import unittest

from unittest.mock import patch

from langchain_core.messages import AIMessage, ToolMessage

from agent.settings import AgentSettings
from agent.graph import build_graph
from agent.runner import run_agent


class ScriptedModel:

    def __init__(self, answers):

        self.answers = iter(answers)
        self.inputs = []

    def invoke(self, messages):

        self.inputs.append(messages)

        return next(self.answers)


def tool_call(name, args, call_id="call_1"):

    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": name,
                "args": args,
                "id": call_id,
                "type": "tool_call",
            }
        ],
    )


DEBT_ARGS = {
    "monthly_income_tnd": 2500,
    "existing_monthly_debt_tnd": 200,
    "max_debt_ratio": 0.4,
}


SIM_ARGS = {
    "duration_months": 180,
    "annual_nominal_rate_pct": 9,
    "amount_tnd": 80000,
}


class TestAgent(unittest.TestCase):

    def setup_runtime(self, answers, settings=None):

        settings = settings or AgentSettings()

        model = ScriptedModel(answers)

        graph = build_graph(
            settings=settings,
            model=model,
            legacy_finalizer=True,
        )

        runtime = patch(
            "agent.runner.get_runtime",
            return_value=(settings, graph),
        )

        runtime.start()
        self.addCleanup(runtime.stop)

        debt_guard = patch(
            "agent.nodes.has_verified_debt_rule",
            return_value=True,
        )

        debt_guard.start()
        self.addCleanup(debt_guard.stop)

        return model

    def test_no_tool(self):

        self.setup_runtime([
            AIMessage(content="[answered] Bonjour !"),
        ])

        result = run_agent("Bonjour", "t1")

        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["tool_calls"], [])
        self.assertEqual(result["llm_calls"], 1)

    def test_single_tool(self):

        model = self.setup_runtime([
            tool_call("calculate_debt_capacity", DEBT_ARGS),
            AIMessage(content="[answered] Capacite : 800 TND."),
        ])

        result = run_agent("Calculate capacity", "t2")

        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["llm_calls"], 2)
        self.assertEqual(len(result["tool_calls"]), 1)

        trace = result["tool_calls"][0]

        self.assertEqual(
            trace["result"]["data"]["max_monthly_payment_tnd"],
            800,
        )

        self.assertIsInstance(
            model.inputs[1][-1],
            ToolMessage,
        )

    def test_sequential_tools(self):

        self.setup_runtime([
            tool_call("calculate_debt_capacity", DEBT_ARGS),
            tool_call(
                "simulate_credit",
                {
                    "duration_months": 180,
                    "annual_nominal_rate_pct": 9,
                    "target_monthly_payment_tnd": 800,
                },
                "call_2",
            ),
            AIMessage(content="[answered] Simulation terminee."),
        ])

        result = run_agent("Calcul sequentiel au taux annuel suppose de 9 %", "t3")

        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["llm_calls"], 3)

        self.assertEqual(
            [t["tool_name"] for t in result["tool_calls"]],
            ["calculate_debt_capacity", "simulate_credit"],
        )

    def test_parallel_tools(self):

        calls = (
            tool_call(
                "calculate_debt_capacity",
                DEBT_ARGS,
                "parallel_1",
            ).tool_calls
            + tool_call(
                "simulate_credit",
                SIM_ARGS,
                "parallel_2",
            ).tool_calls
        )

        self.setup_runtime([
            AIMessage(content="", tool_calls=calls),
            AIMessage(content="[answered] Deux calculs termines."),
        ])

        result = run_agent("Calculs independants au taux annuel suppose de 9 %", "t4")

        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["llm_calls"], 2)
        self.assertEqual(len(result["tool_calls"]), 2)

    def test_abstention(self):

        self.setup_runtime([
            AIMessage(content="[abstained] Information absente."),
        ])

        result = run_agent("Unknown information", "t5")

        self.assertEqual(result["status"], "abstained")

    def test_refusal(self):

        self.setup_runtime([
            AIMessage(content="[refused] Hors perimetre."),
        ])

        result = run_agent("Cooking recipe", "t6")

        self.assertEqual(result["status"], "refused")

    def test_clarification(self):

        self.setup_runtime([
            AIMessage(
                content="[needs_clarification] Quel montant ?"
            ),
        ])

        result = run_agent("Simulate a credit", "t7")

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

    def test_invalid_question(self):

        result = run_agent(" ", "t8")

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

    def test_invalid_thread(self):

        result = run_agent("Bonjour", "")

        self.assertEqual(result["status"], "error")

    def test_invalid_tool_arguments(self):

        self.setup_runtime([
            tool_call(
                "calculate_debt_capacity",
                {**DEBT_ARGS, "max_debt_ratio": 40},
            ),
            AIMessage(
                content="[needs_clarification] Ratio invalide."
            ),
        ])

        result = run_agent("Invalid ratio", "t9")

        self.assertEqual(
            result["tool_calls"][0]["result"]["status"],
            "invalid_input",
        )

    def test_repeated_call_stops(self):

        self.setup_runtime([
            tool_call("calculate_debt_capacity", DEBT_ARGS),
            tool_call(
                "calculate_debt_capacity",
                DEBT_ARGS,
                "call_2",
            ),
        ])

        result = run_agent("Repeated call", "t10")

        self.assertEqual(result["status"], "error")
        self.assertEqual(len(result["tool_calls"]), 1)

    def test_llm_budget(self):

        self.setup_runtime(
            [
                tool_call(
                    "calculate_debt_capacity",
                    DEBT_ARGS,
                ),
            ],
            AgentSettings(max_llm_calls=1),
        )

        result = run_agent("Budget test", "t11")

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["llm_calls"], 1)

    def test_tool_budget(self):

        self.setup_runtime(
            [
                tool_call(
                    "calculate_debt_capacity",
                    DEBT_ARGS,
                ),
                tool_call(
                    "simulate_credit",
                    SIM_ARGS,
                    "call_2",
                ),
            ],
            AgentSettings(
                max_tool_calls=1,
                max_parallel_tools=1,
            ),
        )

        result = run_agent("Tool budget test", "t12")

        self.assertEqual(result["status"], "error")
        self.assertEqual(len(result["tool_calls"]), 1)

    def test_model_failure(self):

        self.setup_runtime([])

        result = run_agent("Failure test", "t13")

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["llm_calls"], 1)

    def test_invalid_final_status(self):

        self.setup_runtime([
            AIMessage(content="Unstructured response"),
        ])

        result = run_agent("Test", "t14")

        self.assertEqual(result["status"], "error")

    def test_source_traceability(self):

        self.setup_runtime([
            tool_call("calculate_debt_capacity", DEBT_ARGS),
            AIMessage(content="[answered] 800 TND."),
        ])

        result = run_agent("Capacity", "t15")

        self.assertEqual(
            result["sources"][0]["source_id"],
            "CALC_DEBT_001",
        )

        self.assertGreaterEqual(
            result["tool_calls"][0]["latency_ms"],
            0,
        )

    def test_response_contract(self):

        self.setup_runtime([
            AIMessage(content="[answered] Bonjour"),
        ])

        result = run_agent("Bonjour", "t16")

        self.assertEqual(
            set(result),
            {
                "answer",
                "status",
                "sources",
                "tool_calls",
                "llm_calls",
                "latency_ms",
                "thread_id",
            },
        )

        json.dumps(result, allow_nan=False)

    def test_conversation_memory(self):

        model = self.setup_runtime([
            AIMessage(content="[answered] First answer"),
            AIMessage(content="[answered] Second answer"),
        ])

        run_agent("First question", "memory")
        run_agent("Second question", "memory")

        contents = [
            message.content
            for message in model.inputs[1]
        ]

        self.assertIn("First question", contents)
        self.assertIn("Second question", contents)

    def test_thread_isolation(self):

        model = self.setup_runtime([
            AIMessage(content="[answered] First answer"),
            AIMessage(content="[answered] Second answer"),
        ])

        run_agent("Private question A", "thread_a")
        run_agent("Private question B", "thread_b")

        contents = [
            message.content
            for message in model.inputs[1]
        ]

        self.assertNotIn("Private question A", contents)

    def test_turn_metrics_reset(self):

        self.setup_runtime([
            tool_call("calculate_debt_capacity", DEBT_ARGS),
            AIMessage(content="[answered] 800 TND"),
            AIMessage(content="[answered] Bonjour"),
        ])

        first = run_agent("Calculate", "reset")
        second = run_agent("Bonjour", "reset")

        self.assertEqual(len(first["tool_calls"]), 1)
        self.assertEqual(second["tool_calls"], [])
        self.assertEqual(second["sources"], [])
        self.assertEqual(second["llm_calls"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
