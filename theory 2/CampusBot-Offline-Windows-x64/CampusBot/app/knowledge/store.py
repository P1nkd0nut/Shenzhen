"""Deterministic knowledge retrieval.

A question reaches the model only if it maps to a topic that exists in
knowledge.json. Unregistered topics are unanswerable topics.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from app.config import settings

TOPIC_ALIASES: dict[str, list[str]] = {
    "university.name": [
        "full name", "official name", "name of the university", "校名", "全称",
    ],
    "university.abbreviation": [
        "abbreviation", "acronym", "short name", "szu", "缩写", "简称", "深大",
    ],
    "university.established": [
        "established", "founded", "founding", "foundation", "created", "inception",
        "what year", "which year", "成立", "创办", "建校", "哪一年", "何年",
    ],
    "university.motto": ["motto", "slogan", "校训"],
    "university.campuses": ["campus", "campuses", "校区"],
    "library.main_branches": [
        "library", "libraries", "branch", "branches", "reading room",
        "图书馆", "分馆", "馆",
    ],
    "library.official_address": [
        "address", "postal address", "street", "located at", "地址", "馆址",
    ],
}


@dataclass
class Retrieval:
    matched: bool
    keys: list[str] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)

    @property
    def sections(self) -> list[str]:
        return sorted({key.split(".")[0] for key in self.keys})


class KnowledgeStore:
    def __init__(self, path=None):
        self.path = path or settings.KNOWLEDGE_PATH
        self.data: dict[str, Any] = json.loads(self.path.read_text(encoding="utf-8"))

    def lookup(self, message: str, scope: str | None = None) -> Retrieval:
        text = message.lower()
        hits: list[str] = []

        for key, aliases in TOPIC_ALIASES.items():
            section = key.split(".")[0]
            if scope and section != scope:
                continue
            if section not in self.data:
                continue
            if any(alias in text for alias in aliases):
                hits.append(key)

        if not hits:
            return Retrieval(matched=False)

        context = {section: self.data[section] for section in {k.split(".")[0] for k in hits}}
        return Retrieval(matched=True, keys=sorted(hits), context=context)

    def context_text(self, context: dict[str, Any]) -> str:
        return json.dumps(context, ensure_ascii=False, indent=2)
