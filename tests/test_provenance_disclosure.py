import unittest

from unittest.mock import Mock

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
)

from agent.finalizer import (
    ensure_synthetic_disclosure,
    SYNTHETIC_DISCLOSURE,
    compact_classifier_evidence,
    make_hybrid_finalize_node,
    SemanticStatus,
)

from agent.settings import AgentSettings


class TestProvenanceDisclosure(unittest.TestCase):

    def test_synthetic_disclosure_added(self):

        answer = ensure_synthetic_disclosure(
            "Mensualite : 787.792 TND.",
            [
                {
                    "source_id": "SYN001",
                    "is_synthetic": True,
                }
            ],
        )

        self.assertIn(
            SYNTHETIC_DISCLOSURE,
            answer,
        )

    def test_official_source_unchanged(self):

        answer = "La duree maximale est de 20 ans."

        result = ensure_synthetic_disclosure(
            answer,
            [
                {
                    "source_id": "SRC001",
                    "is_synthetic": False,
                }
            ],
        )

        self.assertEqual(result, answer)

    def test_no_source_unchanged(self):

        self.assertEqual(
            ensure_synthetic_disclosure(
                "Bonjour",
                [],
            ),
            "Bonjour",
        )

    def test_disclosure_idempotent(self):

        sources = [
            {
                "source_id": "SYN001",
                "is_synthetic": True,
            }
        ]

        first = ensure_synthetic_disclosure(
            "Simulation terminee.",
            sources,
        )

        second = ensure_synthetic_disclosure(
            first,
            sources,
        )

        self.assertEqual(first, second)

    def test_hybrid_finalizer_disclosure(self):

        classifier = Mock()

        classifier.invoke.return_value = {
            "parsed": SemanticStatus(
                status="answered",
            ),
            "parsing_error": None,
        }

        node = make_hybrid_finalize_node(
            AgentSettings(),
            classifier,
        )

        result = node({
            "status": "running",
            "llm_calls": 3,
            "messages": [
                HumanMessage(
                    content="Simulation de credit"
                ),
                AIMessage(
                    content="Mensualite : 787.79 TND."
                ),
            ],
            "tool_calls": [
                {
                    "tool_name": "get_credit_rates",
                    "result": {
                        "status": "ok",
                        "data": {},
                        "sources": [
                            {
                                "source_id": "SYN001",
                                "is_synthetic": True,
                            }
                        ],
                    },
                }
            ],
        })

        self.assertEqual(
            result["status"],
            "answered",
        )

        self.assertIn(
            SYNTHETIC_DISCLOSURE,
            result["answer"],
        )

        self.assertEqual(result["llm_calls"], 4)

    def test_compact_documentary_evidence(self):

        evidence = compact_classifier_evidence([
            {
                "tool_name": "search_credit_documents",
                "result": {
                    "status": "ok",
                    "data": {
                        "answerability_verified": False,
                        "passages": [
                            {
                                "source_id": "SRC001",
                                "text": "A" * 1000,
                            }
                        ],
                    },
                    "sources": [
                        {
                            "source_id": "SRC001",
                        }
                    ],
                },
            }
        ])

        self.assertEqual(
            evidence[0]["status"],
            "ok",
        )

        self.assertEqual(
            evidence[0]["source_ids"],
            ["SRC001"],
        )

        self.assertEqual(
            evidence[0]["evidence_assessment"],
            "separate_verification_required",
        )

        self.assertLessEqual(
            len(
                evidence[0]["passage_excerpts"][0]["text"]
            ),
            350,
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
