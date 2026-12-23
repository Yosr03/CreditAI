import json
import unittest

from rag.pipeline import search_documents
from tools.document_tool import search_credit_documents


class TestRAGPipeline(unittest.TestCase):

    def assert_valid_response(self, result):

        self.assertEqual(
            set(result),
            {"status", "data", "sources", "message"}
        )

        json.dumps(result, allow_nan=False)

    def assert_document(self, result, expected):

        self.assert_valid_response(result)

        self.assertEqual(result["status"], "ok")

        passages = result["data"]["passages"]

        self.assertIn(
            expected,
            {p["document_id"] for p in passages}
        )

        source_ids = {
            s["source_id"] for s in result["sources"]
        }

        for passage in passages:
            self.assertIn(
                passage["source_id"], source_ids
            )

        for source in result["sources"]:
            self.assertIs(source["is_synthetic"], False)

    def test_semantic_duration(self):

        result = search_documents(
            "Duree maximale du Credit Direct"
        )

        self.assert_document(result, "SRC001-S01")

    def test_semantic_debt_capacity(self):

        result = search_documents(
            "Capacite de remboursement du Credit Direct"
        )

        self.assert_document(result, "SRC001-S01")

    def test_semantic_complementary_rate(self):

        result = search_documents(
            "Quel est le taux du credit complementaire ?"
        )

        self.assert_document(result, "SRC002-S12")

    def test_exact_section(self):

        result = search_documents(
            "Quel est le pourcentage exige ?",
            exact_reference="Autofinancement"
        )

        self.assert_document(result, "SRC001-S03")

    def test_exact_pdf_reference(self):

        result = search_documents(
            "Quels sont les engagements ?",
            exact_reference="SRC005-P04-S01"
        )

        self.assert_document(
            result, "SRC005-P04-S01"
        )

    def test_unknown_reference(self):

        result = search_documents(
            "Informations sur Mouaten Plus",
            exact_reference="Mouaten Plus"
        )

        self.assertEqual(result["status"], "not_found")
        self.assert_valid_response(result)

    def test_ambiguous_reference(self):

        result = search_documents(
            "Quelles sont les assurances ?",
            exact_reference="Assurances"
        )

        self.assertEqual(
            result["status"], "needs_clarification"
        )

    def test_empty_query(self):

        result = search_documents("")

        self.assertEqual(
            result["status"], "invalid_input"
        )

    def test_empty_reference(self):

        result = search_documents(
            "Question valide",
            exact_reference=""
        )

        self.assertEqual(
            result["status"], "invalid_input"
        )

    def test_real_document_tool(self):

        result = search_credit_documents(
            query="Quelle est la duree maximale du Credit Direct ?"
        )

        self.assert_document(result, "SRC001-S01")

    def test_answerability_not_overclaimed(self):

        result = search_documents(
            "Quelle est la duree maximale du Credit Direct ?"
        )

        self.assertEqual(result["status"], "ok")

        self.assertIs(
            result["data"]["answerability_verified"],
            False
        )


if __name__ == "__main__":
    unittest.main()
