import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from rag.runtime import get_vector_store
from rag.vector_store import (
    VectorStore,
    corpus_fingerprint
)
from rag.chunking import build_chunks
from rag.domain_enrichment import build_enriched_chunks


class TestRuntimeV2(unittest.TestCase):

    def setUp(self):
        get_vector_store.cache_clear()

    def tearDown(self):
        get_vector_store.cache_clear()

    def test_separate_indexes(self):
        v1 = get_vector_store("v1")
        v2 = get_vector_store("v2")

        self.assertIsNot(v1, v2)

        self.assertEqual(v1.index.d, 384)
        self.assertEqual(v2.index.d, 384)

        self.assertEqual(v1.index.ntotal, 32)
        self.assertEqual(v2.index.ntotal, 32)

        self.assertNotEqual(
            corpus_fingerprint(v1.chunks),
            corpus_fingerprint(v2.chunks)
        )

    def test_independent_cache(self):
        for variant in ("v1", "v2"):
            with self.subTest(variant=variant):
                first = get_vector_store(variant)
                second = get_vector_store(variant)

                self.assertIs(first, second)

    def test_invalid_variant(self):
        with self.assertRaises(ValueError):
            get_vector_store("unknown")

    def test_v2_reconstruction(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "faiss"

            with patch(
                "rag.vector_store.INDEX_DIR", base
            ):
                store = get_vector_store("v2")

                directory = base.parent / "faiss_v2"

                self.assertTrue(
                    (directory / "index.faiss").is_file()
                )

                self.assertEqual(store.index.ntotal, 32)

                loaded = VectorStore.load(
                    directory,
                    expected_chunks=build_enriched_chunks()
                )

                self.assertEqual(
                    corpus_fingerprint(store.chunks),
                    corpus_fingerprint(loaded.chunks)
                )

    def test_wrong_corpus_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "faiss_v2"

            store = get_vector_store("v2")
            store.save(directory)

            with self.assertRaises(ValueError):
                VectorStore.load(
                    directory,
                    expected_chunks=build_chunks()
                )

    def test_incomplete_index_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "faiss"
            directory = base.parent / "faiss_v2"

            directory.mkdir()

            (directory / "manifest.json").write_text(
                "{}",
                encoding="utf-8"
            )

            with patch(
                "rag.vector_store.INDEX_DIR", base
            ):
                with self.assertRaises(ValueError):
                    get_vector_store("v2")


    def test_missing_index_file_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "faiss"
            directory = base.parent / "faiss_v2"

            store = get_vector_store("v2")
            store.save(directory)

            (directory / "index.faiss").unlink()

            get_vector_store.cache_clear()

            with patch("rag.vector_store.INDEX_DIR", base):
                with self.assertRaisesRegex(
                    ValueError, "Incomplete vector index"
                ):
                    get_vector_store("v2")

            self.assertFalse(
                (directory / "index.faiss").exists()
            )

    def test_corrupted_index_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "faiss"
            directory = base.parent / "faiss_v2"

            store = get_vector_store("v2")
            store.save(directory)

            index_path = directory / "index.faiss"
            index_path.write_bytes(b"corrupted index")

            get_vector_store.cache_clear()

            with patch("rag.vector_store.INDEX_DIR", base):
                with self.assertRaisesRegex(
                    ValueError, "Index integrity check failed"
                ):
                    get_vector_store("v2")

            self.assertEqual(
                index_path.read_bytes(),
                b"corrupted index"
            )


if __name__ == "__main__":
    unittest.main()
