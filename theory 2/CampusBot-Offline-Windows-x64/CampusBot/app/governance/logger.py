"""Structured audit logging for the fused harness."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from app.config.settings import LOG_DIR

AUDIT_JSONL = "audit.jsonl"
AUDIT_TEXT = "audit.log"


def log_audit(
    user: str,
    role: str,
    skill_name: str,
    status: str,
    duration: float,
    request_id: str,
    detail: str = "",
    knowledge_keys: list[str] | None = None,
) -> dict[str, Any]:
    record = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "request_id": request_id,
        "user": user,
        "role": role,
        "skill": skill_name,
        "status": status,
        "duration_seconds": round(duration, 3),
        "knowledge_keys": knowledge_keys or [],
        "detail": detail,
    }
    line = (
        f"{record['timestamp']} | {request_id} | user={user} | role={role} | "
        f"skill={skill_name} | status={status} | {record['duration_seconds']}s | {detail}\n"
    )

    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_DIR / AUDIT_JSONL, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        with open(LOG_DIR / AUDIT_TEXT, "a", encoding="utf-8") as handle:
            handle.write(line)
    except OSError:
        pass

    localappdata = os.getenv("LOCALAPPDATA")
    if localappdata:
        try:
            sys_log_dir = Path(localappdata) / "CampusBot Offline" / "logs"
            sys_log_dir.mkdir(parents=True, exist_ok=True)
            with open(sys_log_dir / AUDIT_TEXT, "a", encoding="utf-8") as handle:
                handle.write(line)
        except OSError:
            pass

    return record
