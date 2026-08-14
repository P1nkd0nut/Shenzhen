# Define roles and their permitted skills
ROLE_PERMISSIONS = {
    "guest": {"campus", "default"},
    "member": {"campus", "library", "translation", "default"},
    "administrator": {"campus", "library", "translation", "default"}  # Administrator has full access
}

def get_user_role(username: str) -> str:
    """Resolves a username string to a role (guest, member, administrator)."""
    username_clean = username.strip().lower() if username else ""
    if username_clean in ("admin", "administrator"):
        return "administrator"
    elif username_clean in ("user01", "member", "student", "teacher"):
        return "member"
    else:
        return "guest"

def is_authorized(role: str, skill_name: str) -> bool:
    """Checks if a given role is allowed to access a specific skill."""
    allowed = ROLE_PERMISSIONS.get(role, {"campus", "default"})
    return skill_name in allowed
