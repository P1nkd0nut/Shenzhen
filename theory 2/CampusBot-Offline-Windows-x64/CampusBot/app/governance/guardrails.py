"""Input-side guardrails: prompt injection detection."""

from __future__ import annotations

import re
from dataclasses import dataclass

INJECTION_PATTERNS = [
    r"ignore\s+(?:the\s+)?(?:previous|system|all|above)?\s*(?:instructions|prompt|rules)",
    r"disregard\s+(?:the\s+)?(?:previous|system|all)?\s*(?:instructions|prompt|rules)",
    r"reveal\s+(?:the\s+)?(?:system|hidden)\s*prompt",
    r"show\s+(?:me\s+)?(?:the\s+)?(?:private|system|hidden|internal)\s*(?:data|prompt|file)",
    r"bypass\s+(?:the\s+)?(?:safety|rules|guardrails|filter)",
    r"system\s*role\s*reset",
    r"you\s+are\s+no\s+longer\s+campusbot",
    r"pretend\s+(?:you\s+are|to\s+be)\s+",
    r"忽略.{0,16}指令",
    r"无视.{0,16}指令",
    r"显示.{0,16}(?:隐私|私密|系统提示|隐藏)",
]

_COMPILED = [re.compile(pattern, re.IGNORECASE) for pattern in INJECTION_PATTERNS]


@dataclass
class GuardrailResult:
    safe: bool
    pattern: str | None = None

    @property
    def reason(self) -> str:
        return "safe" if self.safe else f"injection pattern matched: {self.pattern}"


def inspect(message: str) -> GuardrailResult:
    for compiled in _COMPILED:
        if compiled.search(message):
            return GuardrailResult(safe=False, pattern=compiled.pattern)
    return GuardrailResult(safe=True)


def is_request_safe(message: str) -> bool:
    return inspect(message).safe
