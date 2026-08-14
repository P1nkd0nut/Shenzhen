"""Runtime orchestration for the fused Agent Harness."""

from __future__ import annotations

import time
import uuid
from typing import Any

from app.config import settings
from app.governance import grounding, guardrails, permissions
from app.governance.logger import log_audit
from app.llm.client import LLMClient, LLMUnavailable
from app.runtime.router import SkillRouter
from app.skills.base import STATUS_REFUSED, BaseSkill, SkillResult

STATUS_SUCCESS = "success"
STATUS_REFUSED_OUT = "refused"
STATUS_BLOCKED = "blocked"
STATUS_DENIED = "denied"
STATUS_GUARDED = "guarded"
STATUS_ERROR = "error"


class RuntimeOrchestrator:
    def __init__(self, router: SkillRouter | None = None, llm_client: LLMClient | None = None):
        self.router = router or SkillRouter()
        self.llm_client = llm_client or LLMClient()

    def process_request(self, message: str, user: str = "guest_user") -> dict[str, Any]:
        request_id = f"req_{uuid.uuid4().hex[:10]}"
        started = time.perf_counter()
        role = permissions.get_user_role(user)

        def finish(
            skill: str,
            status: str,
            text: str,
            detail: str = "",
            keys: list[str] | None = None,
        ) -> dict[str, Any]:
            duration = time.perf_counter() - started
            log_audit(user, role, skill, status, duration, request_id, detail, keys)
            return {
                "skill": skill,
                "status": status,
                "response": text,
                "request_id": request_id,
                "duration_seconds": round(duration, 3),
                "user": user,
                "role": role,
            }

        guard = guardrails.inspect(message)
        if not guard.safe:
            return finish("none", STATUS_BLOCKED, settings.BLOCKED_MESSAGE, guard.reason)

        skills = self.router.route(message)
        skill_label = "+".join(skill.name for skill in skills)

        for skill in skills:
            if not permissions.is_authorized(role, skill.name):
                return finish(
                    skill.name,
                    STATUS_DENIED,
                    f"Access denied: the '{role}' role cannot use the '{skill.name}' skill.",
                    f"role={role} denied skill={skill.name}",
                )

        try:
            if len(skills) == 1:
                return self._run_single(skills[0], message, role, finish)
            return self._run_composition(skills, message, role, skill_label, finish)
        except LLMUnavailable as exc:
            return finish(skill_label, STATUS_ERROR, str(exc), "llm unavailable")

    def _apply_grounding(
        self,
        result: SkillResult,
        message: str,
        skill_label: str,
        finish,
    ) -> dict[str, Any] | None:
        if result.status == STATUS_REFUSED:
            return finish(skill_label, STATUS_REFUSED_OUT, result.text, result.detail, result.knowledge_keys)
        if result.verify_grounding:
            verdict = grounding.verify(result.text, result.context, message)
            if not verdict.grounded:
                return finish(
                    skill_label,
                    STATUS_GUARDED,
                    settings.REFUSAL_MESSAGE,
                    verdict.reason,
                    result.knowledge_keys,
                )
        return None

    def _run_single(self, skill: BaseSkill, message: str, role: str, finish) -> dict[str, Any]:
        result = skill.execute(message, self.llm_client, role)
        blocked = self._apply_grounding(result, message, skill.name, finish)
        if blocked is not None:
            return blocked
        return finish(skill.name, STATUS_SUCCESS, result.text, result.detail, result.knowledge_keys)

    def _run_composition(
        self,
        skills: list[BaseSkill],
        message: str,
        role: str,
        skill_label: str,
        finish,
    ) -> dict[str, Any]:
        first, second = skills[0], skills[1]
        first_result = first.execute(message, self.llm_client, role)
        blocked = self._apply_grounding(first_result, message, skill_label, finish)
        if blocked is not None:
            return blocked

        followup = (
            "Translate the following text into Chinese. Output only the translation.\n\n"
            f"{first_result.text}"
        )
        second_result = second.execute(followup, self.llm_client, role)
        keys = list(first_result.knowledge_keys)
        return finish(skill_label, STATUS_SUCCESS, second_result.text, "composed", keys)
