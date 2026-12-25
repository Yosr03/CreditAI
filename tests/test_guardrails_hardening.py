"""Regression tests for the guardrails wire contract; no live LLM calls."""
import unittest
from unittest.mock import patch
from guardrails.validation import output_guardrail, run_pipeline


def good_result():
    return {"answer":"Test", "status":"answered", "sources":[], "tool_calls":[],
            "llm_calls":1, "latency_ms":1.2, "thread_id":"t"}


def good_trace():
    return {"tool_name":"calculate_debt_capacity","arguments":{"monthly_income_tnd":2500},
            "result":{"status":"ok","data":{"max_monthly_payment_tnd":800},
                      "sources":[],"message":"Calculated"},"latency_ms":0.1}


class GuardrailHardeningTests(unittest.TestCase):
    def check_rejected(self,result):
        validation=output_guardrail(result,"t")
        self.assertFalse(validation["passed"])
        self.assertIsNone(validation["result"])

    def test_valid_no_tool(self):
        self.assertTrue(output_guardrail(good_result(),"t")["passed"])

    def test_valid_trace(self):
        r=good_result();r["tool_calls"]=[good_trace()]
        self.assertTrue(output_guardrail(r,"t")["passed"])

    def test_unhashable_status(self):
        r=good_result();r["status"]=[]
        self.check_rejected(r)

    def test_unhashable_source_type(self):
        r=good_result();r["sources"]=[{"source_id":"SRC001","source_type":[],
           "title":"Test","reference":"Test","page":None,"url":None,"is_synthetic":False}]
        self.check_rejected(r)

    def test_overflow_latency(self):
        r=good_result();r["latency_ms"]=10**400
        self.check_rejected(r)

    def test_non_finite_latency(self):
        r=good_result();r["latency_ms"]=float("nan")
        self.check_rejected(r)

    def test_integer_trace(self):
        r=good_result();r["tool_calls"]=[123]
        self.check_rejected(r)

    def test_missing_trace_fields(self):
        r=good_result();r["tool_calls"]=[{}]
        self.check_rejected(r)

    def test_invalid_trace_arguments(self):
        r=good_result();t=good_trace();t["arguments"]=[];r["tool_calls"]=[t]
        self.check_rejected(r)

    def test_invalid_trace_result(self):
        r=good_result();t=good_trace();t["result"]="bad";r["tool_calls"]=[t]
        self.check_rejected(r)

    def test_invalid_trace_sources(self):
        r=good_result();t=good_trace();t["result"]["sources"]=[3];r["tool_calls"]=[t]
        self.check_rejected(r)

    def test_non_finite_nested_result(self):
        r=good_result();t=good_trace();t["result"]["data"]["bad"]=float("inf");r["tool_calls"]=[t]
        self.check_rejected(r)

    def test_circular_extra_payload(self):
        r=good_result();r["extra"]=r
        self.check_rejected(r)

    def test_pipeline_rejects_malformed_status(self):
        r=good_result();r["status"]=[]
        with patch("guardrails.validation.run_agent",return_value=r):
            result=run_pipeline("Question","t")
        self.assertEqual(result["status"],"error")
        self.assertFalse(result["guardrails"]["passed"])

    def test_pipeline_validator_failure(self):
        with patch("guardrails.validation.run_agent",return_value=good_result()), patch("guardrails.validation.output_guardrail",side_effect=RuntimeError("private error")):
            result=run_pipeline("Question","t")
        self.assertEqual(result["status"],"error")
        self.assertFalse(result["guardrails"]["passed"])
        self.assertEqual(result["sources"],[])
        self.assertEqual(result["tool_calls"],[])
        self.assertNotIn("private error",result["answer"])

if __name__=="__main__":
    unittest.main()
