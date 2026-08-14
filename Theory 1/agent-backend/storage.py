from __future__ import annotations

import json
import os
import re
from copy import deepcopy
from pathlib import Path
from threading import RLock
from typing import Any


EMAIL_PATTERN = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
API_KEY_PATTERN = re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")
BEARER_PATTERN = re.compile(
    r"\bBearer\s+[A-Za-z0-9._~+/=-]{8,}",
    re.IGNORECASE,
)
INLINE_SECRET_PATTERN = re.compile(
    r"\b(api[_ -]?key|token|password)\s*[:=]\s*[^\s,;]+",
    re.IGNORECASE,
)
SENSITIVE_KEYS = {"api_key", "authorization", "token", "password", "email"}


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if key.lower() in SENSITIVE_KEYS else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str):
        safe = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", value)
        safe = API_KEY_PATTERN.sub("[REDACTED_API_KEY]", safe)
        safe = BEARER_PATTERN.sub("Bearer [REDACTED_TOKEN]", safe)
        return INLINE_SECRET_PATTERN.sub(
            lambda match: f"{match.group(1)}=[REDACTED_SECRET]",
            safe,
        )
    return value


def contains_secret(value: Any) -> bool:
    if isinstance(value, dict):
        return any(
            key.lower() in SENSITIVE_KEYS or contains_secret(item)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return any(contains_secret(item) for item in value)
    if isinstance(value, str):
        return any(
            pattern.search(value)
            for pattern in (API_KEY_PATTERN, BEARER_PATTERN, INLINE_SECRET_PATTERN)
        )
    return False


class SessionStore:
    def __init__(self) -> None:
        self._histories: dict[str, list[dict[str, Any]]] = {}
        self._lock = RLock()

    def append(self, session_id: str, message: dict[str, Any]) -> None:
        with self._lock:
            self._histories.setdefault(session_id, []).append(deepcopy(message))

    def history(self, session_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return deepcopy(self._histories.get(session_id, []))

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._histories.pop(session_id, None)


class MemoryStore:
    def __init__(
        self,
        path: str | Path | None = None,
        *,
        defaults: dict[str, list[str]] | None = None,
    ) -> None:
        self.path = Path(path) if path is not None else None
        self._lock = RLock()
        self._memories = deepcopy(defaults or {})
        if self.path and self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._memories = {
                        str(key).upper(): [str(item) for item in value]
                        for key, value in loaded.items()
                        if isinstance(value, list)
                    }
            except (OSError, json.JSONDecodeError):
                pass

    def fetch(self, customer_id: str) -> list[str]:
        with self._lock:
            return list(self._memories.get(customer_id.upper(), []))

    def remember(self, customer_id: str, fact: str) -> bool:
        customer_id = customer_id.upper()
        fact = fact.strip()
        if not fact:
            raise ValueError("fact must not be empty")
        if contains_secret(fact):
            raise ValueError("Sensitive credentials cannot be stored in customer memory.")
        with self._lock:
            facts = self._memories.setdefault(customer_id, [])
            if fact in facts:
                return False
            facts.append(fact)
            self._persist()
            return True

    def _persist(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(self._memories, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        os.replace(temporary, self.path)


class TicketStore:
    def __init__(self) -> None:
        self._tickets: list[dict[str, Any]] = []
        self._lock = RLock()

    def create(
        self,
        *,
        customer_id: str,
        reason: str,
        priority: str,
        related_products: list[str],
    ) -> dict[str, Any]:
        with self._lock:
            ticket = {
                "ticket_id": f"TKT-{len(self._tickets) + 1:04d}",
                "customer_id": customer_id.upper(),
                "reason": reason,
                "priority": priority,
                "related_products": [item.upper() for item in related_products],
                "status": "open",
            }
            self._tickets.append(ticket)
            return deepcopy(ticket)

    def list_all(self) -> list[dict[str, Any]]:
        with self._lock:
            return deepcopy(self._tickets)


class AuditStore:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else None
        self._events: list[dict[str, Any]] = []
        self._lock = RLock()

    def record(self, event: dict[str, Any]) -> None:
        safe_event = redact(deepcopy(event))
        with self._lock:
            self._events.append(safe_event)
            if self.path is not None:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(safe_event, ensure_ascii=False) + "\n")

    def for_request(self, request_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return [
                deepcopy(event)
                for event in self._events
                if event.get("request_id") == request_id
            ]


class FailureInjector:
    def __init__(self) -> None:
        self._failures: dict[tuple[str, str], dict[str, Any]] = {}
        self._lock = RLock()

    def fail_next(
        self,
        session_id: str,
        tool_name: str,
        error_type: str,
        *,
        count: int = 1,
    ) -> None:
        if count < 1:
            raise ValueError("count must be positive")
        with self._lock:
            self._failures[(session_id, tool_name)] = {
                "error_type": error_type,
                "remaining": count,
            }

    def set_persistent(self, session_id: str, tool_name: str, error_type: str) -> None:
        with self._lock:
            self._failures[(session_id, tool_name)] = {
                "error_type": error_type,
                "remaining": None,
            }

    def consume(self, session_id: str, tool_name: str) -> str | None:
        key = (session_id, tool_name)
        with self._lock:
            failure = self._failures.get(key)
            if failure is None:
                return None
            remaining = failure["remaining"]
            if remaining is not None:
                remaining -= 1
                if remaining <= 0:
                    self._failures.pop(key, None)
                else:
                    failure["remaining"] = remaining
            return str(failure["error_type"])

    def clear(self, session_id: str, tool_name: str | None = None) -> None:
        with self._lock:
            if tool_name is not None:
                self._failures.pop((session_id, tool_name), None)
                return
            for key in [key for key in self._failures if key[0] == session_id]:
                self._failures.pop(key, None)

    def status(self, session_id: str) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {
                tool_name: deepcopy(value)
                for (stored_session, tool_name), value in self._failures.items()
                if stored_session == session_id
            }
