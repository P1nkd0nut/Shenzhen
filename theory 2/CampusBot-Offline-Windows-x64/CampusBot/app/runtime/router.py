"""Skill router. Returns one skill, or a knowledge+translation pair for composition."""

from __future__ import annotations

from app.knowledge.store import KnowledgeStore
from app.skills import (
    AdminSkill,
    BaseSkill,
    CampusSkill,
    FallbackSkill,
    LibrarySkill,
    TranslationSkill,
)


class SkillRouter:
    def __init__(self, store: KnowledgeStore | None = None):
        store = store or KnowledgeStore()
        self.admin = AdminSkill()
        self.translation = TranslationSkill()
        self.library = LibrarySkill(store)
        self.campus = CampusSkill(store)
        self.fallback = FallbackSkill()
        self.skills: list[BaseSkill] = [
            self.admin,
            self.translation,
            self.library,
            self.campus,
            self.fallback,
        ]

    def route(self, message: str) -> list[BaseSkill]:
        if self.admin.matches(message):
            return [self.admin]

        knowledge: BaseSkill | None = None
        if self.library.matches(message):
            knowledge = self.library
        elif self.campus.matches(message):
            knowledge = self.campus

        wants_translation = self.translation.matches(message)
        if knowledge and wants_translation:
            return [knowledge, self.translation]
        if wants_translation:
            return [self.translation]
        if knowledge:
            return [knowledge]
        return [self.fallback]

    def registry(self) -> dict[str, str]:
        return {skill.name: skill.description for skill in self.skills}
