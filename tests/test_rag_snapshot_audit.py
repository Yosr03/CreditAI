import importlib.util
import pathlib
import unittest

MODULE = pathlib.Path(__file__).resolve().parents[1] / "evaluation/dataset_audit/audit_snapshot.py"
spec = importlib.util.spec_from_file_location("audit_snapshot", MODULE)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class SnapshotChecks(unittest.TestCase):
    def sample(self, **kwargs):
        return dict({"question_id":"A","query":"Crédit ?", "expected_status":"ok","expected_document_ids":["D1"],"expected_facts":["fait"],"evidence_groups":[["D1"]]},**kwargs)

    def test_normalize(self):
        self.assertEqual(audit.normalize("CRÉDIT ?"),"credit")

    def test_corruption(self):
        self.assertTrue(audit.possible_corruption("Cr?dit"))
        self.assertFalse(audit.possible_corruption("Crédit ?"))

    def test_valid(self):
        self.assertEqual(audit.check_rows([self.sample()],{"D1"})["issues"],[])

    def test_unknown_document(self):
        self.assertEqual(audit.check_rows([self.sample()],{"D2"})["issue_counts"],{"unknown_document":1})

    def test_pending(self):
        self.assertEqual(audit.check_rows([self.sample(annotation_status="pending_review")],{"D1"})["issue_counts"],{"pending_human_review":1})

    def test_invalid_status(self):
        self.assertEqual(audit.check_rows([self.sample(expected_status="bad")],{"D1"})["issue_counts"],{"invalid_status":1})

    def test_duplicate(self):
        report=audit.check_rows([self.sample(),self.sample()],{"D1"})
        self.assertEqual(report["duplicate_ids"],["A"])
        self.assertEqual(report["duplicate_query_reference_pairs"],1)

    def test_group_difference(self):
        report=audit.check_rows([self.sample(evidence_groups=[["D2"]])],{"D1","D2"})
        self.assertEqual(report["issue_counts"],{"evidence_group_difference":1})

    def test_shared_documents_not_queries(self):
        r=audit.overlap([self.sample()],[self.sample(question_id="B",query="Autre question")])
        self.assertEqual(r["document_ids_shared"],1)
        self.assertEqual(r["normalized_queries_shared"],0)

    def test_fingerprint_stable_key_order(self):
        self.assertEqual(audit.fingerprint([{"x":1,"y":2}]),audit.fingerprint([{"y":2,"x":1}]))

    def test_invalid_jsonl(self):
        with self.assertRaises(ValueError):
            audit.jsonl(b'[]\n')

if __name__=="__main__":
    unittest.main()
