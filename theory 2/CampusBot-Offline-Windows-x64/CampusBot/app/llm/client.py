"""Ollama client. Raises LLMUnavailable so tests can run without FastAPI."""

from __future__ import annotations

import httpx

from app.config import settings


class LLMUnavailable(RuntimeError):
    pass


class LLMClient:
    def __init__(self, url: str | None = None, model: str | None = None):
        self.url = url or settings.OLLAMA_URL
        self.model = model or settings.OLLAMA_MODEL

    def query(self, system_prompt: str, user_prompt: str) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "think": False,
            "options": settings.LLM_OPTIONS,
        }

        try:
            response = httpx.post(self.url, json=payload, timeout=settings.LLM_TIMEOUT)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMUnavailable(
                f"The local model is unavailable. Start Ollama and check the model: {self.model}."
            ) from exc

        answer = response.json().get("message", {}).get("content", "").strip()
        if not answer:
            raise LLMUnavailable("The model returned an empty response.")
        return answer
