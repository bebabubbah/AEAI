from __future__ import annotations

from functools import lru_cache

from app.ai.providers.base import (
    ChatMessage,
    GenerationResult,
    InferenceError,
    InferenceProvider,
    NullProvider,
)
from app.core.config import get_settings


@lru_cache
def get_provider() -> InferenceProvider:
    settings = get_settings()
    if settings.ai_provider == "ollama":
        from app.ai.providers.ollama import OllamaProvider

        return OllamaProvider(
            settings.ollama_base_url, settings.ollama_model, settings.ollama_timeout_seconds
        )
    return NullProvider()


__all__ = [
    "ChatMessage",
    "GenerationResult",
    "InferenceError",
    "InferenceProvider",
    "NullProvider",
    "get_provider",
]
