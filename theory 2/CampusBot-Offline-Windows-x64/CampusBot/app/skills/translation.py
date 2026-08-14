"""Translation skill. Does not receive knowledge context and skips grounding."""

from __future__ import annotations

from app.llm.client import LLMClient
from app.skills.base import BaseSkill, SkillResult

TRIGGERS = {
    "translate",
    "translation",
    "in chinese",
    "into chinese",
    "to chinese",
    "in english",
    "into english",
    "to english",
    "into korean",
    "翻译",
    "译成",
    "翻譯",
}

SYSTEM_PROMPT = (
    "You are a translation assistant. Translate only the text requested by the user. "
    "Do not add an introduction, explanation, or commentary. Reply in the target "
    "language requested. Use plain text without Markdown formatting."
)


class TranslationSkill(BaseSkill):
    name = "translation"
    description = "Translates user-supplied text between languages"

    def matches(self, message: str) -> bool:
        text = message.lower()
        return any(trigger in text for trigger in TRIGGERS)

    def execute(self, message: str, llm_client: LLMClient, user_role: str = "guest") -> SkillResult:
        answer = llm_client.query(SYSTEM_PROMPT, f"Translation request:\n{message}")
        return SkillResult(text=answer, used_llm=True, verify_grounding=False)
