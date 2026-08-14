from __future__ import annotations

import importlib
import json

import pytest


storage_module = importlib.import_module("agent-backend.storage")
executor_module = importlib.import_module("agent-backend.tool_executor")


def context(session_id: str, *, request_id: str, confirmed: bool = False):
    return executor_module.ExecutionContext(
        session_id=session_id,
        role="sales",
        confirmed=confirmed,
        request_id=request_id,
    )


def test_session_histories_are_isolated() -> None:
    sessions = storage_module.SessionStore()
    sessions.append("session-a", {"role": "user", "content": "P101"})
    sessions.append("session-b", {"role": "user", "content": "P102"})

    assert sessions.history("session-a") == [{"role": "user", "content": "P101"}]
    assert sessions.history("session-b") == [{"role": "user", "content": "P102"}]


def test_memory_writes_are_persisted_atomically(tmp_path) -> None:
    path = tmp_path / "memories.json"
    memories = storage_module.MemoryStore(path, defaults={"C1001": []})

    changed = memories.remember("C1001", "Prefers morning delivery")

    assert changed is True
    assert memories.fetch("C1001") == ["Prefers morning delivery"]
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "C1001": ["Prefers morning delivery"]
    }
    assert list(tmp_path.glob("*.tmp")) == []


def test_memory_store_rejects_credentials_before_writing(tmp_path) -> None:
    secret = "sk-" + ("SYNTHETIC" * 4)
    path = tmp_path / "memories.json"
    memories = storage_module.MemoryStore(path, defaults={"C1001": []})

    with pytest.raises(
        ValueError,
        match="Sensitive credentials cannot be stored",
    ):
        memories.remember("C1001", f"api_key={secret}")

    assert secret not in str(memories.fetch("C1001"))
    assert not path.exists() or secret not in path.read_text(encoding="utf-8")


def test_transient_timeout_retries_once_and_then_succeeds(tmp_path) -> None:
    failures = storage_module.FailureInjector()
    audit = storage_module.AuditStore(tmp_path / "audit.jsonl")
    failures.fail_next("session-a", "query_inventory", "timeout")
    executor = executor_module.build_default_executor(
        failure_injector=failures,
        audit_store=audit,
        max_retries=1,
    )

    result = executor.execute(
        "query_inventory",
        {"product_id": "P101"},
        context("session-a", request_id="retry-request"),
    )

    assert result.ok is True
    assert result.attempt == 2
    assert [event["status"] for event in audit.for_request("retry-request")] == [
        "timeout",
        "success",
    ]


def test_persistent_timeout_stops_after_retry_limit(tmp_path) -> None:
    failures = storage_module.FailureInjector()
    failures.set_persistent("session-a", "query_inventory", "timeout")
    executor = executor_module.build_default_executor(
        failure_injector=failures,
        audit_store=storage_module.AuditStore(tmp_path / "audit.jsonl"),
        max_retries=1,
    )

    result = executor.execute(
        "query_inventory",
        {"product_id": "P101"},
        context("session-a", request_id="persistent-request"),
    )

    assert result.ok is False
    assert result.error_code == "timeout"
    assert result.retryable is True
    assert result.attempt == 2


def test_failure_injection_is_scoped_to_one_session(tmp_path) -> None:
    failures = storage_module.FailureInjector()
    failures.set_persistent("session-a", "query_inventory", "timeout")
    executor = executor_module.build_default_executor(
        failure_injector=failures,
        audit_store=storage_module.AuditStore(tmp_path / "audit.jsonl"),
        max_retries=0,
    )

    unaffected = executor.execute(
        "query_inventory",
        {"product_id": "P101"},
        context("session-b", request_id="session-b-request"),
    )

    assert unaffected.ok is True


def test_ticket_creation_requires_confirmation_and_returns_an_id(tmp_path) -> None:
    tickets = storage_module.TicketStore()
    executor = executor_module.build_default_executor(
        ticket_store=tickets,
        audit_store=storage_module.AuditStore(tmp_path / "audit.jsonl"),
    )
    arguments = {
        "customer_id": "C1001",
        "reason": "P103 shortage",
        "priority": "high",
        "related_products": ["P103"],
    }

    blocked = executor.execute(
        "create_support_ticket",
        arguments,
        context("session-a", request_id="ticket-1", confirmed=False),
    )
    created = executor.execute(
        "create_support_ticket",
        arguments,
        context("session-a", request_id="ticket-2", confirmed=True),
    )

    assert blocked.error_code == "confirmation_required"
    assert created.ok is True
    assert created.data["ticket_id"] == "TKT-0001"
    assert tickets.list_all()[0]["priority"] == "high"


def test_audit_log_does_not_store_customer_email(tmp_path) -> None:
    audit = storage_module.AuditStore(tmp_path / "audit.jsonl")
    executor = executor_module.build_default_executor(audit_store=audit)

    result = executor.execute(
        "get_customer_history",
        {"customer_id": "C1001"},
        context("session-a", request_id="customer-request"),
    )

    assert result.ok is True
    assert "alice.j@example.com" not in (tmp_path / "audit.jsonl").read_text(
        encoding="utf-8"
    )


def test_recursive_redaction_masks_secrets_inside_ordinary_string_fields() -> None:
    api_key = "sk-" + ("A" * 32)
    bearer_token = "Bearer " + ("B" * 32)
    inline_token = "token=" + ("C" * 24)
    source = {
        "fact": f"Customer supplied credential {api_key}",
        "nested": [
            f"Authorization was {bearer_token}",
            {"note": f"Temporary {inline_token}"},
        ],
    }

    safe = storage_module.redact(source)
    encoded = json.dumps(safe)

    assert api_key not in encoded
    assert bearer_token not in encoded
    assert inline_token not in encoded
    assert "[REDACTED_API_KEY]" in encoded
    assert "[REDACTED_TOKEN]" in encoded
    assert source["fact"].endswith(api_key)
