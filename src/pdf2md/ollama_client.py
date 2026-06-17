"""Thin wrapper over a local Ollama server (no cloud AI).

Kept deliberately small and side-effect-light so tests can substitute a fake.
"""

from __future__ import annotations

import time
from pathlib import Path


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, model: str, host: str, retries: int = 2, timeout: float = 600.0):
        self.model = model
        self.host = host
        self.retries = retries
        self.timeout = timeout
        self._client = None

    def _ensure(self):
        if self._client is None:
            try:
                import ollama
            except Exception as exc:  # pragma: no cover
                raise OllamaError(
                    "The 'ollama' package is not installed. `pip install ollama`."
                ) from exc
            self._client = ollama.Client(host=self.host, timeout=self.timeout)
        return self._client

    def transcribe(self, system: str, user: str, image_path: Path | None = None) -> str:
        """Run one chat turn and return the assistant's text content.

        In image mode `image_path` is attached to the user message.
        """
        client = self._ensure()
        message = {"role": "user", "content": user}
        if image_path is not None:
            message["images"] = [str(image_path)]
        messages = [{"role": "system", "content": system}, message]

        # Low-but-nonzero temperature + a repeat penalty: temperature 0 (greedy)
        # makes vision models collapse into sentence-repetition loops they cannot
        # escape; a touch of randomness plus repeat_penalty/repeat_last_n breaks
        # such loops while still suppressing the high-temperature hallucination
        # and sign-offs. Generous num_ctx keeps dense pages from truncating.
        options = {
            "temperature": 0.2,
            "top_p": 0.9,
            "repeat_penalty": 1.3,
            "repeat_last_n": 256,
            "num_ctx": 8192,
        }

        last_exc: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                resp = client.chat(model=self.model, messages=messages, options=options)
                return (resp.get("message") or {}).get("content", "") or ""
            except Exception as exc:  # connection refused, model missing, etc.
                last_exc = exc
                if attempt < self.retries:
                    time.sleep(1.0 * (attempt + 1))
        raise OllamaError(
            f"Ollama call failed (model={self.model!r}, host={self.host}). "
            f"Is the server running and the model pulled? Last error: {last_exc}"
        )
