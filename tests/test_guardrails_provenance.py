"""End-to-end pipeline-contract tests with a stubbed agent, no live model."""
import unittest
from unittest.mock import patch
from guardrails.validation import run_pipeline, SYNTHETIC_WARNING


def source(**change):
    value = {"source_id":"SRC001","source_type":"document","title":"Credit",
         "reference":"Section A","page":1,"url":"https://example.test/doc","is_synthetic":False}
    value.update(change)
    return value


def result(sources=None, traces=None, status="answered"):
    return {"answer":"Test", "status":status, "sources":sources or [], "tool_calls":traces or [],
            "llm_calls":1, "latency_ms":1.2, "thread_id":"t"}


def trace(sources=None, status="ok"):
    return {"tool_name":"search_credit_documents","arguments":{"query":"test"},
            "result":{"status":status,"data":{},"sources":sources or [],"message":"Test"},"latency_ms":0.1}


class ProvenanceTests(unittest.TestCase):
    def run_agent_result(self, r):
        with patch("guardrails.validation.run_agent", return_value=r):
            return run_pipeline("Question","t")

    def assert_blocked(self, r, violation):
        output = self.run_agent_result(r)
        self.assertEqual(output["status"],"error")
        self.assertFalse(output["guardrails"]["passed"])
        self.assertIn(violation,output["guardrails"]["violations"])
        self.assertEqual(output["sources"],[])
        self.assertEqual(output["tool_calls"],[])

    def test_no_tool_greeting_is_allowed(self):
        self.assertTrue(self.run_agent_result(result())["guardrails"]["passed"])

    def test_matching_source_is_allowed(self):
        self.assertTrue(self.run_agent_result(result([source()],[trace([source()])]))["guardrails"]["passed"])

    def test_source_without_tool_is_blocked(self):
        self.assert_blocked(result([source()]),"source:0:not_supported_by_successful_tool")

    def test_source_from_failed_tool_is_blocked(self):
        self.assert_blocked(result([source()],[trace([source()],"error")],status="error"),"source:0:not_supported_by_successful_tool")

    def test_source_id_mismatch(self):
        self.assert_blocked(result([source(source_id="SRC999")],[trace([source()])]),"source:0:not_supported_by_successful_tool")

    def test_source_page_mismatch(self):
        self.assert_blocked(result([source(page=2)],[trace([source()])]),"source:0:not_supported_by_successful_tool")

    def test_source_url_mismatch(self):
        self.assert_blocked(result([source(url="https://example.test/other")],[trace([source()])]),"source:0:not_supported_by_successful_tool")

    def test_source_synthetic_flag_mismatch(self):
        self.assert_blocked(result([source()],[trace([source(is_synthetic=True)])]),"source:0:not_supported_by_successful_tool")

    def test_invalid_nested_source(self):
        self.assert_blocked(result(traces=[trace([{"source_id":"SRC001"}])]),"tool_call:0:source:0:invalid_metadata")

    def test_conflicting_synthetic_flag(self):
        self.assert_blocked(result(traces=[trace([source()]),trace([source(is_synthetic=True)])]),"tool_call:1:source:0:conflicting_synthetic_flag")

    def test_synthetic_used_but_not_cited_discloses(self):
        r=result(traces=[trace([source(is_synthetic=True)])])
        output=self.run_agent_result(r)
        self.assertTrue(output["guardrails"]["passed"])
        self.assertIn(SYNTHETIC_WARNING,output["answer"])
        self.assertEqual(output["sources"],[])
        self.assertEqual(r["answer"],"Test")

    def test_synthetic_disclosure_not_duplicated(self):
        s=source(is_synthetic=True)
        output=self.run_agent_result(result([s],[trace([s])]))
        self.assertEqual(output["answer"].count(SYNTHETIC_WARNING),1)

    def test_unknown_tool_status(self):
        self.assert_blocked(result(traces=[trace(status="fake")],status="abstained"),"tool_call:0:unknown_tool_status")

    def test_answer_from_failed_tools_only(self):
        self.assert_blocked(result(traces=[trace(status="not_found")]),"answered_without_successful_tool")

    def test_abstention_is_preserved(self):
        output=self.run_agent_result(result(traces=[trace(status="not_found")],status="abstained"))
        self.assertTrue(output["guardrails"]["passed"])
        self.assertEqual(output["status"],"abstained")

    def test_mixed_results_are_left_to_business_logic(self):
        output=self.run_agent_result(result([source()],[trace([source()]),trace(status="error")]))
        self.assertTrue(output["guardrails"]["passed"])

    def test_citation_subset_allowed(self):
        output=self.run_agent_result(result([source()],[trace([source(),source(page=2)])]))
        self.assertTrue(output["guardrails"]["passed"])

if __name__=="__main__":
    unittest.main()
