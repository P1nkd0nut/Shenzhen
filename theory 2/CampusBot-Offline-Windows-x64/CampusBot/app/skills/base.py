"""Skill interface. Skills return a SkillResult so the runtime can audit and ground."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.llm.client import LLMClient

STATUS_SUCCESS = "success"
STATUS_REFUSED = "refused"


@dataclass
class SkillResult:
    text: str
    status: str = STATUS_SUCCESS
    context: dict[str, Any] = field(default_factory=dict)
    knowledge_keys: list[str] = field(default_factory=list)
    used_llm: bool = False
    verify_grounding: bool = False
    detail: str = ""


class BaseSkill:
    name: str = "base"
    description: str = ""

    def matches(self, message: str) -> bool:
        raise NotImplementedError

    def execute(self, message: str, llm_client: LLMClient, user_role: str = "guest") -> SkillResult:
        raise NotImplementedError
