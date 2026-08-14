"""Administrator-only skill for inspecting the audit trail."""

from __future__ import annotations

from app.config.settings import LOG_DIR
from app.llm.client import LLMClient
from app.skills.base import BaseSkill, SkillResult

TRIGGERS = {"audit log", "audit trail", "show logs", "dump knowledge", "export knowledge"}


class AdminSkill(BaseSkill):
    name = "admin"
    description = "Audit trail inspection, administrators only"

    def matches(self, message: str) -> bool:
        text = message.lower()
        return any(trigger in text for trigger in TRIGGERS)

    def execute(self, message: str, llm_client: LLMClient, user_role: str = "guest") -> SkillResult:
        path = LOG_DIR / "audit.log"
        jsonl = LOG_DIR / "audit.jsonl"
        source = jsonl if jsonl.exists() else path
        if not source.exists():
            return SkillResult(text="The audit trail is empty.")
        lines = source.read_text(encoding="utf-8").strip().splitlines()[-10:]
        return SkillResult(text="Last audit entries:\n" + "\n".join(lines))
