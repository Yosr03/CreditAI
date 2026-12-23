import math
import os

from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True)
class AgentSettings:

    model: str = "qwen2.5:3b-instruct-q4_K_M"
    base_url: str = "http://localhost:11434"

    temperature: float = 0.0
    num_ctx: int = 4096
    num_predict: int = 512

    request_timeout_seconds: float = 180.0

    max_llm_calls: int = 12
    max_tool_calls: int = 24
    max_parallel_tools: int = 4

    def __post_init__(self):

        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("Model name cannot be empty.")

        url = urlparse(self.base_url)

        if url.scheme not in {"http", "https"} or not url.hostname:
            raise ValueError("Invalid Ollama base URL.")

        if (
            not math.isfinite(self.temperature)
            or not 0 <= self.temperature <= 2
        ):
            raise ValueError("Invalid temperature.")

        positive_integers = {
            "num_ctx": self.num_ctx,
            "num_predict": self.num_predict,
            "max_llm_calls": self.max_llm_calls,
            "max_tool_calls": self.max_tool_calls,
            "max_parallel_tools": self.max_parallel_tools,
        }

        for name, value in positive_integers.items():

            if (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value <= 0
            ):
                raise ValueError(f"{name} must be a positive integer.")

        if self.num_predict >= self.num_ctx:
            raise ValueError("Output budget must be below context size.")

        if self.max_parallel_tools > self.max_tool_calls:
            raise ValueError("Parallel limit exceeds tool call budget.")

        if (
            not math.isfinite(self.request_timeout_seconds)
            or self.request_timeout_seconds <= 0
        ):
            raise ValueError("Invalid request timeout.")

    @classmethod
    def from_env(cls):

        return cls(
            model=os.getenv(
                "OLLAMA_MODEL",
                cls.model,
            ).strip() or cls.model,

            base_url=os.getenv(
                "OLLAMA_BASE_URL",
                cls.base_url,
            ).strip(),

            temperature=float(os.getenv(
                "CREDITAI_TEMPERATURE",
                str(cls.temperature),
            )),

            num_ctx=int(os.getenv(
                "CREDITAI_NUM_CTX",
                str(cls.num_ctx),
            )),

            num_predict=int(os.getenv(
                "CREDITAI_NUM_PREDICT",
                str(cls.num_predict),
            )),

            request_timeout_seconds=float(os.getenv(
                "CREDITAI_REQUEST_TIMEOUT",
                str(cls.request_timeout_seconds),
            )),

            max_llm_calls=int(os.getenv(
                "CREDITAI_MAX_LLM_CALLS",
                str(cls.max_llm_calls),
            )),

            max_tool_calls=int(os.getenv(
                "CREDITAI_MAX_TOOL_CALLS",
                str(cls.max_tool_calls),
            )),

            max_parallel_tools=int(os.getenv(
                "CREDITAI_MAX_PARALLEL_TOOLS",
                str(cls.max_parallel_tools),
            )),
        )
