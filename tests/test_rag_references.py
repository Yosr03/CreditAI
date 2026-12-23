import unittest

from rag.corpus import load_corpus
from rag.references import (
    normalize_reference,
    find_exact_reference
)


class TestExactReferences(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.records = load_corpus()

    def test_normalization(self):
        self.assertEqual(
            normalize_reference("  Crédit  DIRECT "),
            "credit direct"
        )

    def test_document_id(self):
        result = find_exact_reference(
            self.records, "SRC001-S01"
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(
            result[0]["document_id"], "SRC001-S01"
        )

    def test_source_id(self):
        result = find_exact_reference(
            self.records, "SRC001"
        )
        self.assertEqual(len(result), 6)

    def test_document_title(self):
        result = find_exact_reference(
            self.records, "Le Credit Direct"
        )
        self.assertEqual(len(result), 6)

    def test_pdf_section(self):
        result = find_exact_reference(
            self.records,
            "ENGAGEMENT Credit Epargne Logement"
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(
            result[0]["document_id"],
            "SRC005-P04-S01"
        )
        self.assertEqual(result[0]["page"], 4)

    def test_internal_section(self):
        result = find_exact_reference(
            self.records, "Autofinancement"
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(
            result[0]["document_id"], "SRC001-S03"
        )

    def test_unknown_reference(self):
        result = find_exact_reference(
            self.records, "Mouaten Plus"
        )
        self.assertEqual(result, [])

    def test_partial_reference(self):
        result = find_exact_reference(
            self.records, "ENGAGEMENT"
        )
        self.assertEqual(result, [])

    def test_empty_reference(self):
        with self.assertRaises(ValueError):
            find_exact_reference(self.records, " ")

    def test_invalid_reference(self):
        with self.assertRaises(ValueError):
            find_exact_reference(self.records, 123)

    def test_ambiguous_section(self):
        result = find_exact_reference(
            self.records, "Assurances"
        )
        self.assertEqual(len(result), 2)
        self.assertEqual(
            {r["source_id"] for r in result},
            {"SRC001", "SRC002"}
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
