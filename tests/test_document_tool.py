import copy
import json
import unittest

from unittest.mock import patch

from tools.document_tool import search_credit_documents


BACKEND = "tools.document_tool._search_backend"


def mock_rag_result():
    """
    Synthetic fixture for interface tests only.

    Not a real BH Bank document or a production RAG result.
    """

    return {
        "status": "ok",
        "data": {
            "passages": [
                {
                    "chunk_id": "TEST_CHUNK_001",
                    "source_id": "TEST_DOC_001",
                    "text": "Synthetic documentary test passage.",
                    "score": 0.91,
                }
            ]
        },
        "sources": [
            {
                "source_id": "TEST_DOC_001",
                "source_type": "document",
                "title": "Synthetic test document",
                "reference": "TEST_SECTION",
                "page": 1,
                "url": None,
                "is_synthetic": True,
            }
        ],
        "message": "Test passage retrieved.",
    }


class TestDocumentTool(unittest.TestCase):

    def test_successful_retrieval(self):

        expected = mock_rag_result()

        with patch(BACKEND, return_value=expected):

            result = search_credit_documents("Credit conditions")

        self.assertEqual(result, expected)

    def test_query_forwarding(self):

        with patch(
            BACKEND,
            return_value=mock_rag_result()
        ) as backend:

            search_credit_documents("Credit conditions")

        backend.assert_called_once_with(
            query="Credit conditions",
            exact_reference=None
        )

    def test_exact_reference_forwarding(self):

        with patch(
            BACKEND,
            return_value=mock_rag_result()
        ) as backend:

            search_credit_documents(
                "Find the requested section",
                "TEST_SECTION"
            )

        backend.assert_called_once_with(
            query="Find the requested section",
            exact_reference="TEST_SECTION"
        )

    def test_whitespace_normalization(self):

        with patch(
            BACKEND,
            return_value=mock_rag_result()
        ) as backend:

            search_credit_documents(
                "  Conditions  ",
                "  TEST_SECTION  "
            )

        backend.assert_called_once_with(
            query="Conditions",
            exact_reference="TEST_SECTION"
        )

    def test_empty_query(self):

        with patch(BACKEND) as backend:

            result = search_credit_documents("")

        self.assertEqual(result["status"], "invalid_input")
        backend.assert_not_called()

    def test_whitespace_query(self):

        result = search_credit_documents("   ")

        self.assertEqual(result["status"], "invalid_input")

    def test_non_string_query(self):

        result = search_credit_documents(123)

        self.assertEqual(result["status"], "invalid_input")

    def test_empty_reference(self):

        result = search_credit_documents("Conditions", "")

        self.assertEqual(result["status"], "invalid_input")

    def test_non_string_reference(self):

        result = search_credit_documents("Conditions", 123)

        self.assertEqual(result["status"], "invalid_input")

    def test_not_found(self):

        expected = {
            "status": "not_found",
            "data": {},
            "sources": [],
            "message": "No relevant passage.",
        }

        with patch(BACKEND, return_value=expected):

            result = search_credit_documents("Unknown information")

        self.assertEqual(result, expected)

    def test_backend_unavailable(self):

        with patch(
            BACKEND,
            side_effect=ModuleNotFoundError("rag.pipeline")
        ):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["sources"], [])

    def test_backend_exception(self):

        with patch(
            BACKEND,
            side_effect=RuntimeError("Backend failure")
        ):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "error")

    def test_invalid_response_type(self):

        with patch(BACKEND, return_value="invalid"):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "error")

    def test_missing_response_fields(self):

        with patch(BACKEND, return_value={"status": "ok"}):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "error")

    def test_invalid_status(self):

        invalid = mock_rag_result()
        invalid["status"] = "unknown"

        with patch(BACKEND, return_value=invalid):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "error")

    def test_empty_successful_passages(self):

        invalid = mock_rag_result()
        invalid["data"]["passages"] = []

        with patch(BACKEND, return_value=invalid):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "error")

    def test_missing_passage_source(self):

        invalid = mock_rag_result()
        invalid["sources"] = []

        with patch(BACKEND, return_value=invalid):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "error")

    def test_incomplete_source_metadata(self):

        invalid = mock_rag_result()
        del invalid["sources"][0]["source_id"]

        with patch(BACKEND, return_value=invalid):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "error")

    def test_invalid_source_type(self):

        invalid = mock_rag_result()
        invalid["sources"][0]["source_type"] = "calculation"

        with patch(BACKEND, return_value=invalid):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "error")

    def test_empty_passage_text(self):

        invalid = mock_rag_result()
        invalid["data"]["passages"][0]["text"] = ""

        with patch(BACKEND, return_value=invalid):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "error")

    def test_invalid_retrieval_score(self):

        invalid = mock_rag_result()
        invalid["data"]["passages"][0]["score"] = float("nan")

        with patch(BACKEND, return_value=invalid):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "error")

    def test_synthetic_provenance_preserved(self):

        with patch(BACKEND, return_value=mock_rag_result()):

            result = search_credit_documents("Conditions")

        self.assertTrue(result["sources"][0]["is_synthetic"])

    def test_source_metadata_preserved(self):

        expected = mock_rag_result()
        original = copy.deepcopy(expected)

        with patch(BACKEND, return_value=expected):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["sources"], original["sources"])
        self.assertEqual(expected, original)

    def test_multiple_passages(self):

        expected = mock_rag_result()

        second = copy.deepcopy(expected["data"]["passages"][0])
        second["chunk_id"] = "TEST_CHUNK_002"
        second["score"] = 0.72

        expected["data"]["passages"].append(second)

        with patch(BACKEND, return_value=expected):

            result = search_credit_documents("Conditions")

        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["data"]["passages"]), 2)

    def test_json_serialization(self):

        with patch(BACKEND, return_value=mock_rag_result()):

            result = search_credit_documents("Conditions")

        json.dumps(result, allow_nan=False)

    def test_no_fabricated_fallback(self):

        with patch(BACKEND, side_effect=RuntimeError("Failure")):

            result = search_credit_documents("Maximum debt ratio")

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["data"], {})
        self.assertEqual(result["sources"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
