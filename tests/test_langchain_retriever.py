import math
import unittest

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from rag.langchain_retriever import build_langchain_retriever
from rag.runtime import get_vector_store
from rag.reranker import rerank


class TestLangChainRetriever(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.retriever = build_langchain_retriever()

    def test_retriever_type(self):
        self.assertIsInstance(
            self.retriever, BaseRetriever
        )

    def test_real_retrieval(self):
        docs = self.retriever.invoke(
            "Quelle est la duree maximale du Credit Direct ?"
        )

        self.assertEqual(len(docs), 4)

        self.assertTrue(
            all(isinstance(d, Document) for d in docs)
        )

        self.assertEqual(
            docs[0].metadata["document_id"],
            "SRC001-S01"
        )

    def test_metadata_preserved(self):
        docs = self.retriever.invoke(
            "Quel est le taux du credit complementaire PEL ?"
        )

        required = {
            "chunk_id", "document_id", "source_id",
            "reference", "page", "url", "is_synthetic",
            "bi_encoder_score", "reranker_score"
        }

        for doc in docs:
            self.assertTrue(
                required.issubset(doc.metadata)
            )
            self.assertFalse(doc.metadata["is_synthetic"])
            self.assertTrue(doc.page_content.strip())

    def test_empty_query(self):
        with self.assertRaises(ValueError):
            self.retriever.invoke("   ")

    def test_invalid_top_k(self):
        with self.assertRaises(ValueError):
            build_langchain_retriever(top_k=0)

    def test_invalid_top_n(self):
        with self.assertRaises(ValueError):
            build_langchain_retriever(top_n=0)

    def test_top_n_exceeds_top_k(self):
        retriever = build_langchain_retriever(
            top_k=2, top_n=4
        )

        with self.assertRaises(ValueError):
            retriever.invoke("Credit Direct")

    def test_custom_top_n(self):
        retriever = build_langchain_retriever(
            top_k=10, top_n=2
        )

        docs = retriever.invoke("Credit Direct")

        self.assertEqual(len(docs), 2)

    def test_v1_equivalence(self):

        queries = [
            "Quelle est la duree maximale du Credit Direct ?",
            "Quel est le taux du credit complementaire PEL ?",
            "Quelle est la capacite de remboursement ?",
            "Quelles sont les garanties exigees ?",
            "Quelles sont les conditions du credit anticipe ?"
        ]

        for query in queries:
            with self.subTest(query=query):

                store = get_vector_store("v1")

                passages = rerank(
                    query,
                    store.search(query, top_k=20),
                    top_n=4
                )
                docs = self.retriever.invoke(query)

                self.assertEqual(len(docs), len(passages))

                for doc, passage in zip(docs, passages):

                    self.assertEqual(
                        doc.metadata["chunk_id"],
                        passage["chunk_id"]
                    )

                    self.assertEqual(
                        doc.metadata["source_id"],
                        passage["source_id"]
                    )

                    self.assertEqual(
                        doc.page_content,
                        passage["text"]
                    )

                    self.assertTrue(
                        math.isclose(
                            doc.metadata["reranker_score"],
                            passage["reranker_score"],
                            rel_tol=1e-5,
                            abs_tol=1e-5
                        )
                    )


if __name__ == "__main__":
    unittest.main()
