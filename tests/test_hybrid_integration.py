import unittest

from unittest.mock import patch
from uuid import uuid4

from langchain_core.messages import AIMessage

from agent.finalizer import FinalStatus
from agent.graph import build_graph
from agent.runner import run_agent
from agent.settings import AgentSettings

from tests.test_agent import (
    ScriptedModel,
    tool_call,
    DEBT_ARGS,
)


class FakeClassifier:

    def __init__(self, status="answered", fail=False):

        self.status = status
        self.fail = fail
        self.calls = 0

    def invoke(self, messages):

        self.calls += 1

        if self.fail:

            raise RuntimeError("Classifier failed")

        return {
            "parsed": FinalStatus(status=self.status),
            "parsing_error": None,
        }


class TestHybridIntegration(unittest.TestCase):

    def execute(
        self,
        answers,
        status="answered",
        settings=None,
        executor=None,
        fail=False,
    ):

        settings = settings or AgentSettings()

        model = ScriptedModel(answers)

        classifier = FakeClassifier(
            status=status,
            fail=fail,
        )

        kwargs = {
            "settings": settings,
            "model": model,
            "classifier": classifier,
        }

        if executor is not None:
            kwargs["executor"] = executor

        graph = build_graph(**kwargs)

        with patch(
            "agent.nodes.has_verified_debt_rule",
            return_value=True,
        ):
            with patch(
                "agent.runner.get_runtime",
                return_value=(settings, graph),
            ):

                result = run_agent(
                    "Test CreditAI",
                    str(uuid4()),
                )

        return result, classifier

    def test_greeting_plain_text(self):

        result, classifier = self.execute([
            AIMessage(content="Bonjour !"),
        ])

        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["answer"], "Bonjour !")
        self.assertEqual(result["llm_calls"], 2)
        self.assertEqual(classifier.calls, 1)
        self.assertEqual(result["tool_calls"], [])

    def test_financial_tool_real_execution(self):

        result, classifier = self.execute([
            tool_call(
                "calculate_debt_capacity",
                DEBT_ARGS,
            ),
            AIMessage(content="Capacite : 800 TND."),
        ])

        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["llm_calls"], 3)
        self.assertEqual(classifier.calls, 1)
        self.assertEqual(len(result["tool_calls"]), 1)

        self.assertEqual(
            result["sources"][0]["source_id"],
            "CALC_DEBT_001",
        )

        self.assertEqual(
            result["tool_calls"][0]["result"]["data"][
                "max_monthly_payment_tnd"
            ],
            800,
        )

    def test_missing_information(self):

        result, _ = self.execute(
            [AIMessage(content="Quel montant souhaitez-vous ?")],
            status="needs_clarification",
        )

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

    def test_no_evidence_overrides_error(self):

        def executor(name, arguments):

            return {
                "status": "not_found",
                "data": {},
                "sources": [],
                "message": "No evidence",
            }

        result, _ = self.execute(
            [
                tool_call(
                    "calculate_debt_capacity",
                    DEBT_ARGS,
                ),
                AIMessage(content="Information indisponible."),
            ],
            status="error",
            executor=executor,
        )

        self.assertEqual(result["status"], "abstained")
        self.assertEqual(result["sources"], [])

    def test_backend_failure_overrides_answered(self):

        def executor(name, arguments):

            return {
                "status": "error",
                "data": {},
                "sources": [],
                "message": "Backend unavailable",
            }

        result, _ = self.execute(
            [
                tool_call(
                    "calculate_debt_capacity",
                    DEBT_ARGS,
                ),
                AIMessage(content="Reponse non justifiee."),
            ],
            executor=executor,
        )

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["sources"], [])

    def test_classifier_failure_counted(self):

        result, classifier = self.execute(
            [AIMessage(content="Bonjour")],
            fail=True,
        )

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["llm_calls"], 2)
        self.assertEqual(classifier.calls, 1)

    def test_finalizer_budget(self):

        result, classifier = self.execute(
            [AIMessage(content="Bonjour")],
            settings=AgentSettings(max_llm_calls=1),
        )

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["llm_calls"], 1)
        self.assertEqual(classifier.calls, 0)

    def test_empty_answer(self):

        result, classifier = self.execute([
            AIMessage(content=""),
        ])

        self.assertEqual(result["status"], "error")
        self.assertEqual(classifier.calls, 0)

    def test_refused(self):

        result, _ = self.execute(
            [AIMessage(content="Cette demande est hors perimetre.")],
            status="refused",
        )

        self.assertEqual(result["status"], "refused")


if __name__ == "__main__":
    unittest.main(verbosity=2)
