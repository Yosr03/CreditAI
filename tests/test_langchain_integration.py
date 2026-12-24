import unittest
from unittest.mock import patch

from rag.pipeline import search_documents
from rag.langchain_retriever import build_langchain_retriever


class TestLangChainIntegration(unittest.TestCase):

    def test_semantic_uses_langchain(self):

        retriever = build_langchain_retriever(variant="v2")

        with patch(
            "rag.pipeline.build_langchain_retriever"
        ) as factory:

            factory.return_value.invoke.side_effect = (
                retriever.invoke
            )

            result = search_documents(
                "Duree maximale du Credit Direct"
            )

            factory.assert_called_once_with(
                top_k=10, top_n=4, variant="v2"
            )

            factory.return_value.invoke.assert_called_once()

            self.assertEqual(result["status"], "ok")

            self.assertIn(
                "SRC001-S01",
                {
                    p["document_id"]
                    for p in result["data"]["passages"]
                }
            )

    def test_exact_reference_independent(self):

        with patch(
            "rag.pipeline.build_langchain_retriever"
        ) as factory:

            result = search_documents(
                "Quel est le pourcentage exige ?",
                exact_reference="Autofinancement"
            )

            factory.assert_not_called()

            self.assertEqual(result["status"], "ok")

            self.assertEqual(
                result["data"]["retrieval_mode"],
                "exact_reference"
            )

    def test_retriever_failure(self):

        with patch(
            "rag.pipeline.build_langchain_retriever",
            side_effect=RuntimeError("Test failure")
        ):

            result = search_documents("Credit Direct")

            self.assertEqual(result["status"], "error")
            self.assertEqual(result["sources"], [])


if __name__ == "__main__":
    unittest.main()
