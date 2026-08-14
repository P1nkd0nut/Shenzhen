"""Knowledge-backed skill base: retrieve first, generate only on a hit."""

from __future__ import annotations

from app.config import settings
from app.knowledge.store import KnowledgeStore
from app.llm.client import LLMClient
from app.skills.base import STATUS_REFUSED, STATUS_SUCCESS, BaseSkill, SkillResult


class KnowledgeSkill(BaseSkill):
    scope: str = ""
    system_prompt: str = ""

    def __init__(self, store: KnowledgeStore | None = None):
        self.store = store or KnowledgeStore()

    def matches(self, message: str) -> bool:
        return self.store.lookup(message, scope=self.scope).matched

    def execute(self, message: str, llm_client: LLMClient, user_role: str = "guest") -> SkillResult:
        retrieval = self.store.lookup(message, scope=self.scope)
        if not retrieval.matched:
            return SkillResult(
                text=settings.REFUSAL_MESSAGE,
                status=STATUS_REFUSED,
                detail="retrieval miss: no matching knowledge topic",
            )

        user_prompt = (
            "Knowledge context:\n"
            f"{self.store.context_text(retrieval.context)}\n\n"
            "Answer using only the context above. If the context does not contain the "
            f'answer, reply exactly: "{settings.REFUSAL_MESSAGE}"\n\n'
            f"User question:\n{message}"
        )
        answer = llm_client.query(self.system_prompt, user_prompt)
        return SkillResult(
            text=answer,
            status=STATUS_SUCCESS,
            context=retrieval.context,
            knowledge_keys=retrieval.keys,
            used_llm=True,
            verify_grounding=True,
        )
