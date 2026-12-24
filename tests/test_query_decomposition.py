import unittest

from rag.query_decomposition import decompose_query


class TestQueryDecomposition(unittest.TestCase):

    def test_direct_and_savings(self):
        result = decompose_query(
            "Comparer les durees du Credit Direct et du PEL"
        )
        self.assertEqual(len(result), 2)
        self.assertEqual(
            {x["product_id"] for x in result},
            {"HOME_DIRECT", "HOME_SAVINGS"}
        )

    def test_normal_and_complementary(self):
        result = decompose_query(
            "Quels sont les taux du credit normal et du credit complementaire PEL ?"
        )
        self.assertEqual(len(result), 2)
        self.assertEqual(
            {x["product_id"] for x in result},
            {"HOME_SAVINGS", "HOME_SAVINGS_COMPLEMENTARY"}
        )

    def test_simple_direct(self):
        self.assertEqual(
            decompose_query("Quelle est la duree du Credit Direct ?"),
            []
        )

    def test_simple_pel(self):
        self.assertEqual(
            decompose_query("Quel est le taux du PEL ?"),
            []
        )

    def test_accents_and_case(self):
        result = decompose_query(
            "DURÉES du CRÉDIT DIRECT et du PEL"
        )
        self.assertEqual(len(result), 2)

    def test_unrelated_question(self):
        self.assertEqual(
            decompose_query("Comment ouvrir un compte bancaire ?"),
            []
        )

    def test_empty_query(self):
        self.assertEqual(decompose_query(""), [])

    def test_deterministic(self):
        query = "Comparer les garanties du Credit Direct et du PEL"
        self.assertEqual(
            decompose_query(query),
            decompose_query(query)
        )


if __name__ == "__main__":
    unittest.main()
