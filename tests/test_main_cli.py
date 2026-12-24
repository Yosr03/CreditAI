import io
import json
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

import main


def response(status="answered"):
    return {
        "answer": "Réponse de test",
        "status": status,
        "sources": [],
        "tool_calls": [],
        "llm_calls": 1,
        "latency_ms": 10,
        "thread_id": "test-session",
    }


class TestMainCLI(unittest.TestCase):

    @patch("main.run_backend")
    def test_json_output(self, backend):
        backend.return_value = response()

        output = io.StringIO()

        with redirect_stdout(output), redirect_stderr(io.StringIO()):
            code = main.main([
                "--question", "Bonjour",
                "--thread-id", "test-session",
                "--json",
            ])

        self.assertEqual(code, 0)

        payload = json.loads(output.getvalue())

        self.assertEqual(payload["status"], "answered")
        self.assertEqual(payload["answer"], "Réponse de test")

        backend.assert_called_once_with(
            "Bonjour",
            "test-session",
        )

    @patch("main.run_backend")
    def test_human_readable_output(self, backend):
        backend.return_value = response()

        output = io.StringIO()

        with redirect_stdout(output), redirect_stderr(io.StringIO()):
            code = main.main(["-q", "Bonjour"])

        self.assertEqual(code, 0)
        self.assertIn("Réponse de test", output.getvalue())

    @patch("main.run_backend")
    def test_error_exit_code(self, backend):
        backend.return_value = response("error")

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = main.main(["-q", "Bonjour"])

        self.assertEqual(code, 2)

    @patch("main.run_backend")
    def test_abstention_is_not_technical_failure(self, backend):
        backend.return_value = response("abstained")

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = main.main(["-q", "Question sans preuve"])

        self.assertEqual(code, 0)

    @patch("main.run_backend")
    def test_generated_session_id(self, backend):
        backend.return_value = response()

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            main.main(["-q", "Bonjour"])

        self.assertTrue(
            backend.call_args.args[1].startswith("cli-")
        )

    @patch("main.run_backend")
    def test_backend_exception(self, backend):
        backend.side_effect = RuntimeError("Failure")

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = main.main(["-q", "Bonjour"])

        self.assertEqual(code, 2)

    @patch("main.run_backend")
    def test_interactive_memory(self, backend):
        backend.return_value = response()

        with patch(
            "builtins.input",
            side_effect=["Bonjour", "Et ensuite ?", "quitter"],
        ):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = main.main([
                    "--thread-id", "test-session"
                ])

        self.assertEqual(code, 0)
        self.assertEqual(backend.call_count, 2)

        for call in backend.call_args_list:
            self.assertEqual(call.args[1], "test-session")


if __name__ == "__main__":
    unittest.main()
