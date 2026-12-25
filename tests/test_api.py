"""Tests automatisés du contrat HTTP de CreditAI."""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.server import app


client = TestClient(app)


def response(thread_id="session-001", status="answered"):
    return {
        "answer": "Réponse de test",
        "status": status,
        "sources": [],
        "tool_calls": [],
        "llm_calls": 1,
        "latency_ms": 20,
        "thread_id": thread_id,
        "guardrails": {
            "passed": True,
            "violations": [],
            "nemo": {
                "input": "passed",
                "output": "passed",
            },
        },
    }


class TestCreditAIAPI(unittest.TestCase):

    def test_health(self):
        result = client.get("/api/health")

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["status"], "ok")
        self.assertTrue(result.json()["guardrails_active"])

    @patch("api.server.run_backend")
    def test_chat_contract(self, backend):
        backend.return_value = response()

        result = client.post("/api/chat", json={
            "question": "Bonjour",
            "thread_id": "session-001",
        })

        self.assertEqual(result.status_code, 200)

        payload = result.json()

        self.assertEqual(payload["status"], "answered")
        self.assertEqual(payload["thread_id"], "session-001")
        self.assertEqual(payload["backend_mode"], "guarded_pipeline")
        self.assertTrue(payload["guardrails_active"])
        self.assertTrue(payload["guardrails"]["passed"])
        self.assertEqual(
            payload["guardrails"]["nemo"],
            {"input": "passed", "output": "passed"},
        )

        backend.assert_called_once_with(
            "Bonjour",
            "session-001",
        )

    @patch("api.server.run_backend")
    def test_empty_question(self, backend):
        result = client.post("/api/chat", json={
            "question": "   ",
        })

        self.assertEqual(result.status_code, 422)
        backend.assert_not_called()

    @patch("api.server.run_backend")
    def test_missing_question(self, backend):
        result = client.post("/api/chat", json={})

        self.assertEqual(result.status_code, 422)
        backend.assert_not_called()

    @patch("api.server.run_backend")
    def test_unknown_field(self, backend):
        result = client.post("/api/chat", json={
            "question": "Bonjour",
            "unexpected": True,
        })

        self.assertEqual(result.status_code, 422)
        backend.assert_not_called()

    @patch("api.server.run_backend")
    def test_generated_thread_id(self, backend):
        backend.side_effect = (
            lambda question, thread_id: response(thread_id)
        )

        result = client.post("/api/chat", json={
            "question": "Bonjour",
        })

        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.json()["thread_id"])

    @patch("api.server.run_backend")
    def test_abstention_preserved(self, backend):
        backend.return_value = response(
            status="abstained"
        )

        result = client.post("/api/chat", json={
            "question": "Question sans preuve",
            "thread_id": "session-001",
        })

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["status"], "abstained")

    @patch("api.server.run_backend")
    def test_invalid_backend_contract(self, backend):
        backend.return_value = {
            "status": "invalid",
        }

        with self.assertLogs("api.server", level="ERROR"):
            result = client.post("/api/chat", json={
                "question": "Bonjour",
                "thread_id": "session-001",
            })

        self.assertEqual(result.status_code, 502)

    @patch("api.server.run_backend")
    def test_backend_failure(self, backend):
        backend.side_effect = RuntimeError("Private error")

        with self.assertLogs("api.server", level="ERROR"):
            result = client.post("/api/chat", json={
                "question": "Bonjour",
            })

        self.assertEqual(result.status_code, 503)
        self.assertNotIn("Private error", result.text)

    @patch("api.server.run_backend")
    def test_thread_mismatch(self, backend):
        backend.return_value = response(
            thread_id="another-session"
        )

        with self.assertLogs("api.server", level="ERROR"):
            result = client.post("/api/chat", json={
                "question": "Bonjour",
                "thread_id": "session-001",
            })

        self.assertEqual(result.status_code, 502)

    def test_openapi_documentation(self):
        result = client.get("/openapi.json")

        self.assertEqual(result.status_code, 200)
        self.assertIn("/api/chat", result.json()["paths"])


if __name__ == "__main__":
    unittest.main()
