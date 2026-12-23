import unittest

from unittest.mock import Mock, patch

from pydantic import ValidationError

from agent.finalizer import (
    FinalStatus,
    SemanticStatus,
    classify_status,
    create_status_classifier,
    make_hybrid_finalize_node,
)

from agent.settings import AgentSettings

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
)


class TestSemanticFinalizer(unittest.TestCase):

    def test_four_semantic_statuses(self):

        for status in [
            "answered",
            "abstained",
            "needs_clarification",
            "refused",
        ]:

            with self.subTest(status=status):

                result = SemanticStatus(status=status)

                self.assertEqual(result.status, status)

    def test_error_excluded_from_semantic_schema(self):

        with self.assertRaises(ValidationError):

            SemanticStatus(status="error")

    def test_public_error_status_preserved(self):

        result = FinalStatus(status="error")

        self.assertEqual(result.status, "error")

    def test_classifier_uses_semantic_schema(self):

        llm = Mock()

        with patch(
            "agent.finalizer.create_llm",
            return_value=llm,
        ):

            create_status_classifier(AgentSettings())

        llm.with_structured_output.assert_called_once_with(
            SemanticStatus,
            method="json_schema",
            include_raw=True,
        )

    def test_semantic_output_parsing(self):

        classifier = Mock()

        classifier.invoke.return_value = {
            "parsed": SemanticStatus(
                status="answered",
            ),
            "parsing_error": None,
        }

        result = classify_status(
            classifier,
            "Bonjour",
            "Bonjour !",
            [],
        )

        self.assertEqual(result, "answered")

    def test_technical_failure_without_classifier(self):

        classifier = Mock()

        node = make_hybrid_finalize_node(
            AgentSettings(),
            classifier,
        )

        result = node({
            "status": "running",
            "llm_calls": 2,
            "messages": [
                HumanMessage(
                    content="Recherche documentaire"
                ),
                AIMessage(
                    content="Service indisponible."
                ),
            ],
            "tool_calls": [
                {
                    "tool_name": "search_credit_documents",
                    "result": {
                        "status": "error",
                        "data": {},
                        "sources": [],
                    },
                }
            ],
        })

        self.assertEqual(result["status"], "error")

        self.assertEqual(result["llm_calls"], 2)

        classifier.invoke.assert_not_called()


if __name__ == "__main__":

    unittest.main(verbosity=2)
