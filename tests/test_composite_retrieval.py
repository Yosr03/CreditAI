import unittest

from rag.vector_store import VectorStore
from rag.domain_enrichment import build_enriched_chunks
from rag.composite_retrieval import composite_search
from rag.reranker import rerank


class TestCompositeRetrieval(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.store = VectorStore.build(
            build_enriched_chunks()
        )

    def test_duration_comparison(self):
        result = composite_search(
            self.store,
            "Quelles sont les durees maximales du Credit Direct et du credit normal PEL ?"
        )

        ids = {x["document_id"] for x in result}

        self.assertIn("SRC001-S01", ids)
        self.assertTrue(
            ids.intersection({
                "SRC002-S01",
                "SRC002-S06",
                "SRC002-S07",
                "SRC002-S08",
                "SRC002-S09",
                "SRC002-S10"
            })
        )

    def test_normal_complementary_coverage(self):
        result = composite_search(
            self.store,
            "Quels sont les taux et les conditions du credit normal et du credit complementaire PEL ?"
        )

        ids = {x["document_id"] for x in result}

        self.assertIn("SRC002-S06", ids)
        self.assertIn("SRC002-S12", ids)

    def test_no_duplicate_chunks(self):
        result = composite_search(
            self.store,
            "Comparer les durees du Credit Direct et du PEL"
        )

        ids = [x["chunk_id"] for x in result]

        self.assertEqual(len(ids), len(set(ids)))

    def test_top_four(self):
        result = composite_search(
            self.store,
            "Comparer les taux du Credit Direct et du PEL"
        )

        self.assertEqual(len(result), 4)

    def test_simple_query_unchanged(self):
        query = "Quelle est la duree maximale du Credit Direct ?"

        baseline = rerank(
            query,
            self.store.search(query, top_k=10),
            top_n=4
        )

        result = composite_search(
            self.store,
            query
        )

        self.assertEqual(
            [x["chunk_id"] for x in baseline],
            [x["chunk_id"] for x in result]
        )

    def test_documentary_integrity(self):
        originals = {
            x["chunk_id"]: x
            for x in self.store.chunks
        }

        result = composite_search(
            self.store,
            "Comparer les conditions du Credit Direct et du PEL"
        )

        for item in result:
            original = originals[item["chunk_id"]]

            self.assertEqual(
                item["text"],
                original["text"]
            )

            self.assertEqual(
                item["source_id"],
                original["source_id"]
            )


if __name__ == "__main__":
    unittest.main()
