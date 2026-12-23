import unittest
from collections import Counter

from rag.corpus import load_corpus
from rag.chunking import (
    build_chunks,
    split_text,
    is_table_section,
    CHUNK_SIZE
)


class TestRAGChunking(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.records = load_corpus()
        cls.chunks = build_chunks(cls.records)
        cls.parents = {
            r["document_id"]: r
            for r in cls.records
        }

    def test_section_count(self):
        self.assertEqual(len(self.records), 29)

    def test_chunk_count(self):
        self.assertEqual(len(self.chunks), 32)

    def test_unique_chunk_ids(self):
        ids = [c["chunk_id"] for c in self.chunks]
        self.assertEqual(len(ids), len(set(ids)))

    def test_all_documents_covered(self):
        self.assertEqual(
            {c["document_id"] for c in self.chunks},
            set(self.parents)
        )

    def test_non_empty_chunks(self):
        for chunk in self.chunks:
            self.assertTrue(chunk["text"].strip())

    def test_original_text_preserved(self):
        for chunk in self.chunks:
            parent = self.parents[chunk["document_id"]]
            self.assertIn(chunk["text"], parent["text"])

    def test_no_content_loss(self):
        for doc_id, parent in self.parents.items():

            covered = [False] * len(parent["text"])
            previous_start = -1

            parts = [
                c for c in self.chunks
                if c["document_id"] == doc_id
            ]

            for chunk in parts:
                text = chunk["text"]

                start = parent["text"].find(
                    text, previous_start + 1
                )

                self.assertGreaterEqual(start, 0)

                for i in range(start, start + len(text)):
                    covered[i] = True

                previous_start = start

            for i, char in enumerate(parent["text"]):
                if not char.isspace():
                    self.assertTrue(
                        covered[i],
                        f"Lost content: {doc_id}, position {i}"
                    )

    def test_table_integrity(self):
        tables = [
            r for r in self.records
            if is_table_section(r)
        ]

        self.assertEqual(len(tables), 6)

        for parent in tables:
            chunks = [
                c for c in self.chunks
                if c["document_id"] == parent["document_id"]
            ]

            self.assertEqual(len(chunks), 1)
            self.assertEqual(
                chunks[0]["text"], parent["text"]
            )

    def test_chunk_size(self):
        for chunk in self.chunks:
            if chunk["chunking_strategy"] != "table_preserved":
                self.assertLessEqual(
                    len(chunk["text"]), CHUNK_SIZE
                )

    def test_metadata_preserved(self):
        fields = [
            "source_id",
            "source_type",
            "title",
            "institution",
            "page",
            "section",
            "reference",
            "reference_type",
            "product_ids",
            "url",
            "language",
            "is_synthetic",
            "extraction_method"
        ]

        for chunk in self.chunks:
            parent = self.parents[chunk["document_id"]]

            for field in fields:
                self.assertEqual(
                    chunk[field], parent[field]
                )

    def test_embedding_context(self):
        for chunk in self.chunks:
            parent = self.parents[chunk["document_id"]]

            prefix = parent["embedding_text"].rpartition(
                parent["text"]
            )[0]

            self.assertEqual(
                chunk["embedding_text"],
                prefix + chunk["text"]
            )

    def test_no_synthetic_documents(self):
        for chunk in self.chunks:
            self.assertIs(chunk["is_synthetic"], False)

    def test_deterministic_chunking(self):
        self.assertEqual(
            self.chunks,
            build_chunks(self.records)
        )

    def test_strategy_distribution(self):
        counts = Counter(
            c["chunking_strategy"] for c in self.chunks
        )

        self.assertEqual(counts["section_preserved"], 20)
        self.assertEqual(counts["overlapping_text"], 6)
        self.assertEqual(counts["table_preserved"], 6)

    def test_invalid_parameters(self):
        with self.assertRaises(ValueError):
            split_text("Test", 100, 100)

        with self.assertRaises(ValueError):
            split_text("Test", 0, 0)

    def test_empty_text(self):
        self.assertEqual(split_text(""), [])
        self.assertEqual(split_text("   "), [])


if __name__ == "__main__":
    unittest.main()
