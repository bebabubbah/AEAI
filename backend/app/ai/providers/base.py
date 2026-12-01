"""Model-independent inference interface.

Any language-model backend (local Ollama, a future self-hosted Al Ramsa model served
via llama.cpp/vLLM, etc.) implements :class:`InferenceProvider`. The tutor never
depends on a specific provider, and works with no provider at all.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class ChatMessage:
    role: str  # system | user | assistant
    content: str


@dataclass
class GenerationResult:
    text: str
    provider: str
    model: str
    meta: dict[str, object] = field(default_factory=dict)


class InferenceError(RuntimeError):
    pass


class InferenceProvider(Protocol):
    name: str
    model: str

    def is_available(self) -> bool: ...

    def generate(
        self, messages: list[ChatMessage], *, max_tokens: int = 400, temperature: float = 0.3
    ) -> GenerationResult: ...


class NullProvider:
    """No language model. The Al Ramsa baseline tutor (deterministic, curriculum-grounded) is used alone."""

    name = "none"
    model = ""

    def is_available(self) -> bool:
        return False

    def generate(
        self, messages: list[ChatMessage], *, max_tokens: int = 400, temperature: float = 0.3
    ) -> GenerationResult:
        raise InferenceError("No inference provider configured")
