"""Role resolution and per-skill authorisation.

Guest can only use campus facts (plus fallback refusals).
Member can use campus, library, and translation.
Administrator can use every configured skill, including audit inspection.
"""

from __future__ import annotations

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "guest": {"campus", "fallback"},
    "member": {"campus", "library", "translation", "fallback"},
    "administrator": {"campus", "library", "translation", "fallback", "admin"},
}

_MEMBER_NAMES = {"user01", "member", "student", "teacher", "staff"}
_ADMIN_NAMES = {"admin", "administrator", "root"}


def get_user_role(username: str) -> str:
    name = (username or "").strip().lower()
    if name in _ADMIN_NAMES:
        return "administrator"
    if name in _MEMBER_NAMES:
        return "member"
    return "guest"


def is_authorized(role: str, skill_name: str) -> bool:
    return skill_name in ROLE_PERMISSIONS.get(role, ROLE_PERMISSIONS["guest"])
