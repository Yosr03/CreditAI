import unittest

from unittest.mock import Mock

from agent.finalizer import (
    FinalStatus,
    classify_status,
    collect_verified_sources,
    validate_source_ids,
    resolve_status,
    finalize_response,
)


SOURCE = {
    "source_id": "CALC_DEBT_001",
    "source_type": "calculation",
    "title": "Debt capacity calculation",
    "reference": "income * ratio - debt",
    "page": None,
    "url": None,
    "is_synthetic": False,
}


def trace(status, sources=None):

    return {
        "tool_name": "test_tool",
        "arguments": {},
        "result": {
            "status": status,
            "data": {},
            "sources": sources or [],
            "message": "",
        },
        "latency_ms": 0,
    }


class TestFinalizer(unittest.TestCase):

    def test_answered(self):

        self.assertEqual(
            resolve_status("answered", []),
            ("answered", "classified"),
        )

    def test_refused(self):

        self.assertEqual(
            resolve_status("refused", []),
            ("refused", "classified"),
        )

    def test_clarification(self):

        self.assertEqual(
            resolve_status(
                "needs_clarification", []
            )[0],
            "needs_clarification",
        )

    def test_invalid_status(self):

        self.assertEqual(
            resolve_status("unknown", [])[0],
            "error",
        )

    def test_backend_failure(self):

        self.assertEqual(
            resolve_status(
                "abstained",
                [trace("error")],
            ),
            ("error", "tool_failure"),
        )

    def test_backend_failure_answered(self):

        self.assertEqual(
            resolve_status(
                "answered",
                [trace("error")],
            )[0],
            "error",
        )

    def test_no_answer(self):

        self.assertEqual(
            resolve_status(
                "error",
                [trace("not_found")],
            ),
            ("abstained", "evidence_not_found"),
        )

    def test_unsupported_answer(self):

        self.assertEqual(
            resolve_status(
                "answered",
                [trace("not_found")],
            )[0],
            "abstained",
        )

    def test_invalid_tool_input(self):

        self.assertEqual(
            resolve_status(
                "answered",
                [trace("invalid_input")],
            )[0],
            "error",
        )

    def test_mixed_results(self):

        self.assertEqual(
            resolve_status(
                "answered",
                [
                    trace("ok", [SOURCE]),
                    trace("error"),
                ],
            ),
            ("answered", "mixed_tool_results"),
        )

    def test_verified_sources(self):

        self.assertEqual(
            collect_verified_sources([
                trace("ok", [SOURCE]),
            ]),
            [SOURCE],
        )

    def test_failed_tool_sources_excluded(self):

        self.assertEqual(
            collect_verified_sources([
                trace("error", [SOURCE]),
            ]),
            [],
        )

    def test_duplicate_sources(self):

        self.assertEqual(
            collect_verified_sources([
                trace("ok", [SOURCE]),
                trace("ok", [SOURCE]),
            ]),
            [SOURCE],
        )

    def test_valid_source_id(self):

        self.assertTrue(
            validate_source_ids(
                ["CALC_DEBT_001"],
                [SOURCE],
            )
        )

    def test_invented_source_id(self):

        self.assertFalse(
            validate_source_ids(
                ["not_found"],
                [SOURCE],
            )
        )

    def test_error_message_as_source(self):

        self.assertFalse(
            validate_source_ids(
                ["Document backend unavailable."],
                [],
            )
        )

    def test_empty_answer(self):

        result = finalize_response(
            " ",
            "answered",
            [],
        )

        self.assertEqual(
            result["status"], "error"
        )

    def test_preserve_answer(self):

        result = finalize_response(
            "Votre capacite est de 800 TND.",
            "answered",
            [trace("ok", [SOURCE])],
        )

        self.assertEqual(
            result["answer"],
            "Votre capacite est de 800 TND.",
        )

        self.assertEqual(
            result["sources"],
            [SOURCE],
        )

    def test_failed_answer_replaced(self):

        result = finalize_response(
            "Unsupported answer",
            "answered",
            [trace("error")],
        )

        self.assertEqual(
            result["status"], "error"
        )

        self.assertNotEqual(
            result["answer"],
            "Unsupported answer",
        )

    def test_classifier_success(self):

        classifier = Mock()

        classifier.invoke.return_value = {
            "parsed": FinalStatus(
                status="answered"
            ),
            "parsing_error": None,
        }

        self.assertEqual(
            classify_status(
                classifier,
                "Bonjour",
                "Bonjour !",
                [],
            ),
            "answered",
        )

    def test_classifier_parsing_failure(self):

        classifier = Mock()

        classifier.invoke.return_value = {
            "parsed": None,
            "parsing_error": ValueError(
                "Invalid JSON"
            ),
        }

        with self.assertRaises(ValueError):

            classify_status(
                classifier,
                "Bonjour",
                "Bonjour !",
                [],
            )


if __name__ == "__main__":
    unittest.main()
