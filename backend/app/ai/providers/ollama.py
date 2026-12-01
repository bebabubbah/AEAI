"""Optional local inference through Ollama (https://ollama.com), free and self-hosted.

The model used here is a third-party open-weight model (e.g. Qwen). It is NOT an
Al Ramsa-trained model. Its output is always passed through Al Ramsa validation, which
flags any Arabic it produces that is not in the reviewed Al Ramsa lexicon.
"""

from __future__ import annotations

import re
import time

import httpx

from app.ai.providers.base import ChatMessage, GenerationResult, InferenceError

THINK_BLOCK = re.compile(r"<think>.*?</think>", re.S)


class OllamaProvider:
    name = "ollama"

    def __init__(self, base_url: str, model: str, timeout: float = 60.0):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._available: tuple[float, bool] | None = None

    def is_available(self) -> bool:
        now = time.monotonic()
        if self._available and now - self._available[0] < 30:
            return self._available[1]
        ok = False
        try:
            r = httpx.get(f"{self.base_url}/api/tags", timeout=2.0)
            ok = r.status_code == 200 and any(
                m.get("name") == self.model or m.get("model") == self.model
                for m in r.json().get("models", [])
            )
        except (httpx.HTTPError, ValueError):
            ok = False
        self._available = (now, ok)
        return ok

    def generate(
        self, messages: list[ChatMessage], *, max_tokens: int = 400, temperature: float = 0.3
    ) -> GenerationResult:
        body = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "think": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        try:
            r = httpx.post(f"{self.base_url}/api/chat", json=body, timeout=self.timeout)
            r.raise_for_status()
            data = r.json()
        except (httpx.HTTPError, ValueError) as exc:
            self._available = (time.monotonic(), False)
            raise InferenceError(f"Ollama request failed: {exc}") from exc
        text = THINK_BLOCK.sub("", data.get("message", {}).get("content", "")).strip()
        if not text:
            raise InferenceError("Empty response from model")
        return GenerationResult(
            text=text,
            provider=self.name,
            model=self.model,
            meta={"eval_count": data.get("eval_count"), "total_duration": data.get("total_duration")},
        )
