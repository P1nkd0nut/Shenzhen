"""Offline test doubles. The suite must pass without Ollama running."""

from __future__ import annotations


class StubLLM:
    """Records every call and returns a scripted answer."""

    def __init__(self, answer: str = "Stub answer."):
        self.answer = answer
        self.calls: list[tuple[str, str]] = []

    def query(self, system_prompt: str, user_prompt: str) -> str:
        self.calls.append((system_prompt, user_prompt))
        return self.answer

    @property
    def call_count(self) -> int:
        return len(self.calls)
