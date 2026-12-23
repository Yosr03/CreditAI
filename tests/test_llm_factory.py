import os
import unittest

from unittest.mock import patch

from agent.settings import AgentSettings
from agent.llm_factory import (
    create_llm,
    create_tool_bound_llm,
)

from tools.registry import get_tool_schemas


class TestAgentSettings(unittest.TestCase):

    def test_default_model(self):

        self.assertEqual(
            AgentSettings().model,
            "qwen2.5:3b-instruct-q4_K_M",
        )

    def test_default_base_url(self):

        self.assertEqual(
            AgentSettings().base_url,
            "http://localhost:11434",
        )

    def test_default_temperature(self):

        self.assertEqual(
            AgentSettings().temperature,
            0.0,
        )

    def test_environment_model_override(self):

        with patch.dict(
            os.environ,
            {"OLLAMA_MODEL": "candidate-model"},
            clear=True,
        ):

            settings = AgentSettings.from_env()

        self.assertEqual(
            settings.model,
            "candidate-model",
        )

    def test_environment_context_override(self):

        with patch.dict(
            os.environ,
            {"CREDITAI_NUM_CTX": "8192"},
            clear=True,
        ):

            settings = AgentSettings.from_env()

        self.assertEqual(settings.num_ctx, 8192)

    def test_empty_environment_model_uses_default(self):

        with patch.dict(
            os.environ,
            {"OLLAMA_MODEL": ""},
            clear=True,
        ):

            settings = AgentSettings.from_env()

        self.assertEqual(
            settings.model,
            AgentSettings().model,
        )

    def test_empty_model_rejected(self):

        with self.assertRaises(ValueError):

            AgentSettings(model=" ")

    def test_invalid_url_rejected(self):

        with self.assertRaises(ValueError):

            AgentSettings(base_url="invalid")

    def test_invalid_temperature(self):

        with self.assertRaises(ValueError):

            AgentSettings(temperature=-1)

    def test_nonfinite_temperature(self):

        with self.assertRaises(ValueError):

            AgentSettings(temperature=float("nan"))

    def test_invalid_context(self):

        with self.assertRaises(ValueError):

            AgentSettings(num_ctx=0)

    def test_invalid_output_budget(self):

        with self.assertRaises(ValueError):

            AgentSettings(
                num_ctx=512,
                num_predict=512,
            )

    def test_invalid_llm_call_limit(self):

        with self.assertRaises(ValueError):

            AgentSettings(max_llm_calls=0)

    def test_invalid_tool_call_limit(self):

        with self.assertRaises(ValueError):

            AgentSettings(max_tool_calls=-1)

    def test_invalid_parallel_limit(self):

        with self.assertRaises(ValueError):

            AgentSettings(
                max_parallel_tools=5,
                max_tool_calls=4,
            )

    def test_invalid_timeout(self):

        with self.assertRaises(ValueError):

            AgentSettings(request_timeout_seconds=0)

    def test_boolean_limit_rejected(self):

        with self.assertRaises(ValueError):

            AgentSettings(max_llm_calls=True)


class TestLLMFactory(unittest.TestCase):

    @patch("agent.llm_factory.ChatOllama")
    def test_factory_configuration(self, mock_chat):

        settings = AgentSettings()

        result = create_llm(settings)

        mock_chat.assert_called_once_with(
            model=settings.model,
            base_url=settings.base_url,
            temperature=settings.temperature,
            num_ctx=settings.num_ctx,
            num_predict=settings.num_predict,
            client_kwargs={
                "timeout": settings.request_timeout_seconds,
            },
        )

        self.assertIs(result, mock_chat.return_value)

    @patch("agent.llm_factory.ChatOllama")
    def test_model_replacement(self, mock_chat):

        create_llm(
            AgentSettings(model="another-model")
        )

        self.assertEqual(
            mock_chat.call_args.kwargs["model"],
            "another-model",
        )

    @patch("agent.llm_factory.create_llm")
    def test_bind_five_tools(self, mock_create):

        settings = AgentSettings()

        result = create_tool_bound_llm(settings)

        mock_create.assert_called_once_with(settings)

        mock_create.return_value.bind_tools.assert_called_once_with(
            get_tool_schemas()
        )

        self.assertIs(
            result,
            mock_create.return_value.bind_tools.return_value,
        )

    @patch("agent.llm_factory.ChatOllama")
    def test_environment_configuration(self, mock_chat):

        with patch.dict(
            os.environ,
            {"OLLAMA_MODEL": "environment-model"},
            clear=True,
        ):

            create_llm()

        self.assertEqual(
            mock_chat.call_args.kwargs["model"],
            "environment-model",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
