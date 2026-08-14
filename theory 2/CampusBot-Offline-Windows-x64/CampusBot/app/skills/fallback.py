"""Fallback skill. Never calls the model; used when no knowledge topic matches."""

from __future__ import annotations

from app.config import settings
from app.llm.client import LLMClient
from app.skills.base import STATUS_REFUSED, BaseSkill, SkillResult


class FallbackSkill(BaseSkill):
    name = "fallback"
    description = "Closed-domain refusal for questions outside the knowledge base"

    def matches(self, message: str) -> bool:
        return True

    def execute(self, message: str, llm_client: LLMClient, user_role: str = "guest") -> SkillResult:
        return SkillResult(
            text=settings.REFUSAL_MESSAGE,
            status=STATUS_REFUSED,
            used_llm=False,
            detail="no skill matched: out of knowledge scope",
        )
