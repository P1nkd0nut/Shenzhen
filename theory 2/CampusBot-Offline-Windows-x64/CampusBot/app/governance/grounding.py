"""Post-generation grounding verification."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from app.config.settings import GROUNDING_STOPWORDS

NUMBER_RE = re.compile(r"\d+")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'\-]*")
CAPITALISED_RE = re.compile(r"\b[A-Z][A-Za-z'\-]+\b")


@dataclass
class GroundingResult:
    grounded: bool
    violations: list[str]

    @property
    def reason(self) -> str:
        if self.grounded:
            return "grounded"
        return "unsupported: " + ", ".join(self.violations)


def _tokens(text: str) -> set[str]:
    return {word.lower() for word in WORD_RE.findall(text)}


def verify(answer: str, context: dict[str, Any], question: str = "") -> GroundingResult:
    context_text = json.dumps(context, ensure_ascii=False)
    context_lower = context_text.lower()
    allowed_tokens = _tokens(context_text) | _tokens(question) | GROUNDING_STOPWORDS

    violations: list[str] = []

    for number in NUMBER_RE.findall(answer):
        if number not in context_lower and number not in question:
            violations.append(f"number '{number}'")

    for word in CAPITALISED_RE.findall(answer):
        if word.lower() not in allowed_tokens:
            violations.append(f"term '{word}'")

    seen: set[str] = set()
    unique = [item for item in violations if not (item in seen or seen.add(item))]
    return GroundingResult(grounded=not unique, violations=unique)
