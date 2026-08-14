from __future__ import annotations

import importlib
import json

import pytest
from fastapi.testclient import TestClient


main_module = importlib.import_module("agent-backend.main")
llm_module = importlib.import_module("agent-backend.llm_client")
storage_module = importlib.import_module("agent-backend.storage")


def make_client(turns=(), *, allowed_origins=("https://trusted.example",)):
    runtime = llm_module.FakeLLM(list(turns))
    stores = {
        "sessions": storage_module.SessionStore(),
        "memories": storage_module.MemoryStore(defaults={"C1001": []}),
        "tickets": storage_module.TicketStore(),
        "audit": storage_module.AuditStore(),
        "failures": storage_module.FailureInjector(),
    }
    settings = main_module.AppSettings(
        mode="demo",
        allowed_origins=allowed_origins,
        memory_file=None,
        audit_file=None,
    )
    app = main_module.create_app(settings=settings, runtime=runtime, stores=stores)
    return TestClient(app), app, runtime


def parse_sse(payload: str) -> list[dict]:
    return [
        json.loads(line.removeprefix("data: "))
        for line in payload.splitlines()
        if line.startswith("data: ")
    ]


def test_health_reports_the_injected_runtime_mode() -> None:
    client, _, _ = make_client()

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "react-agent-backend",
        "mode": "fake",
    }


def test_chat_stream_has_session_request_and_explicit_final_status() -> None:
    client, _, _ = make_client([llm_module.ModelTurn(content="Done safely.")])

    response = client.post(
        "/api/chat",
        json={
            "message": "Check the service",
            "session_id": "session-api",
            "request_id": "request-api",
        },
    )
    events = parse_sse(response.text)

    assert response.status_code == 200
    assert events[0]["session_id"] == "session-api"
    assert events[-1]["request_id"] == "request-api"
    assert events[-1]["status"] == "completed"


def test_chat_header_uses_request_scoped_deepseek_without_persisting_key(
    monkeypatch,
) -> None:
    supplied_keys: list[str] = []
    api_key = "sk-" + ("SYNTHETIC" * 4)

    class HeaderRuntime:
        mode = "llm"

        def __init__(self, *, api_key: str):
            supplied_keys.append(api_key)

        def next_turn(self, messages, tools):
            return llm_module.ModelTurn(
                content="Request-scoped LLM completed.",
                status="completed",
            )

    monkeypatch.setattr(main_module, "DeepSeekClient", HeaderRuntime)
    client, app, default_runtime = make_client()

    response = client.post(
        "/api/chat",
        json={
            "message": "Check P101",
            "session_id": "header-session",
            "request_id": "header-request",
        },
        headers={"X-DeepSeek-API-Key": api_key},
    )
    events = parse_sse(response.text)

    assert supplied_keys == [api_key]
    assert events[-1]["mode"] == "llm"
    assert events[-1]["status"] == "completed"
    assert api_key not in response.text
    assert app.state.runtime is default_runtime
    assert not hasattr(app.state, "deepseek_api_key")


def test_chat_without_key_header_preserves_default_runtime() -> None:
    client, app, default_runtime = make_client(
        [llm_module.ModelTurn(content="Demo completed.")]
    )

    response = client.post(
        "/api/chat",
        json={
            "message": "Check P101",
            "session_id": "default-session",
            "request_id": "default-request",
        },
    )
    events = parse_sse(response.text)

    assert events[-1]["mode"] == "fake"
    assert app.state.runtime is default_runtime


def test_run_tool_maps_validation_and_unknown_tool_to_http_errors() -> None:
    client, _, _ = make_client()

    invalid = client.post(
        "/api/run-tool",
        json={
            "tool_name": "query_inventory",
            "arguments": {"product_id": "not-an-id"},
            "session_id": "session-api",
        },
    )
    unknown = client.post(
        "/api/run-tool",
        json={
            "tool_name": "delete_everything",
            "arguments": {},
            "session_id": "session-api",
        },
    )

    assert invalid.status_code == 422
    assert invalid.json()["error_code"] == "validation_error"
    assert unknown.status_code == 404
    assert unknown.json()["error_code"] == "tool_not_found"


def test_run_tool_maps_non_string_identifier_to_validation_error() -> None:
    client, _, _ = make_client()

    response = client.post(
        "/api/run-tool",
        json={
            "tool_name": "query_inventory",
            "arguments": {"product_id": 123},
            "session_id": "session-api",
            "request_id": "malformed-api",
        },
    )

    assert response.status_code == 422
    assert response.json()["ok"] is False
    assert response.json()["error_code"] == "validation_error"
    assert response.json()["request_id"] == "malformed-api"


def test_side_effect_http_call_requires_confirmation() -> None:
    client, _, _ = make_client()

    response = client.post(
        "/api/run-tool",
        json={
            "tool_name": "create_support_ticket",
            "arguments": {
                "customer_id": "C1001",
                "reason": "P103 shortage",
                "related_products": ["P103"],
            },
            "session_id": "session-api",
            "confirmed": False,
        },
    )

    assert response.status_code == 409
    assert response.json()["error_code"] == "confirmation_required"


def test_sales_customer_data_is_redacted_before_browser_or_model_use() -> None:
    client, _, _ = make_client()

    response = client.post(
        "/api/run-tool",
        json={
            "tool_name": "get_customer_history",
            "arguments": {"customer_id": "C1001"},
            "session_id": "session-api",
        },
    )

    assert response.status_code == 200
    assert response.json()["data"]["email"] == "[REDACTED]"
    assert "alice.j@example.com" not in response.text


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        (
            "/api/chat",
            {
                "message": "Check C1001",
                "session_id": "role-chat",
                "request_id": "role-chat",
                "role": "admin",
            },
        ),
        (
            "/api/run-tool",
            {
                "tool_name": "get_customer_history",
                "arguments": {"customer_id": "C1001"},
                "session_id": "role-tool",
                "request_id": "role-tool",
                "role": "admin",
            },
        ),
    ],
)
def test_public_api_rejects_caller_supplied_role(path: str, payload: dict) -> None:
    client, _, _ = make_client()

    response = client.post(path, json=payload)

    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "extra_forbidden"


def test_trace_export_contains_redacted_agent_events() -> None:
    turns = [
        llm_module.ModelTurn(
            tool_calls=(
                llm_module.ToolCall(
                    id="customer-call",
                    name="get_customer_history",
                    arguments={"customer_id": "C1001"},
                ),
            )
        ),
        llm_module.ModelTurn(content="Customer checked."),
    ]
    client, _, _ = make_client(turns)
    client.post(
        "/api/chat",
        json={
            "message": "Check C1001",
            "session_id": "session-api",
            "request_id": "trace-api",
        },
    )

    response = client.get("/api/trace/trace-api")

    assert response.status_code == 200
    assert response.json()["request_id"] == "trace-api"
    assert any(event.get("type") == "final_answer" for event in response.json()["events"])
    assert "alice.j@example.com" not in response.text


def test_sse_and_trace_redact_pii_inside_tool_arguments() -> None:
    email_address = "alice.j@example.com"
    turns = [
        llm_module.ModelTurn(
            tool_calls=(
                llm_module.ToolCall(
                    id="memory-call",
                    name="remember_customer_fact",
                    arguments={"customer_id": "C1001", "fact": email_address},
                ),
            )
        ),
        llm_module.ModelTurn(content="Preference saved."),
    ]
    client, _, _ = make_client(turns)

    chat = client.post(
        "/api/chat",
        json={
            "message": "Save the supplied preference",
            "session_id": "secret-session",
            "request_id": "secret-trace",
            "confirmed": True,
        },
    )
    trace = client.get("/api/trace/secret-trace")

    assert chat.status_code == 200
    assert trace.status_code == 200
    assert email_address not in chat.text
    assert email_address not in trace.text
    assert "[REDACTED_EMAIL]" in chat.text
    assert "[REDACTED_EMAIL]" in trace.text


def test_direct_tool_rejects_secret_before_persistence(tmp_path) -> None:
    api_key = "sk-" + ("D" * 32)
    memory_file = tmp_path / "memories.json"
    settings = main_module.AppSettings(
        mode="demo",
        memory_file=memory_file,
        audit_file=None,
    )
    client = TestClient(main_module.create_app(settings=settings))

    response = client.post(
        "/api/run-tool",
        json={
            "tool_name": "remember_customer_fact",
            "arguments": {"customer_id": "C1001", "fact": api_key},
            "session_id": "secret-direct",
            "request_id": "secret-direct",
            "confirmed": True,
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "business_error"
    assert api_key not in response.text
    assert not memory_file.exists() or api_key not in memory_file.read_text(
        encoding="utf-8"
    )


def test_chaos_failures_are_scoped_to_one_session() -> None:
    client, _, _ = make_client()
    configured = client.post(
        "/api/chaos/toggle",
        json={
            "session_id": "session-failing",
            "tool_name": "query_inventory",
            "error_type": "timeout",
            "mode": "persistent",
        },
    )

    failed = client.post(
        "/api/run-tool",
        json={
            "tool_name": "query_inventory",
            "arguments": {"product_id": "P101"},
            "session_id": "session-failing",
        },
    )
    healthy = client.post(
        "/api/run-tool",
        json={
            "tool_name": "query_inventory",
            "arguments": {"product_id": "P101"},
            "session_id": "session-healthy",
        },
    )

    assert configured.status_code == 200
    assert failed.status_code == 504
    assert failed.json()["error_code"] == "timeout"
    assert healthy.status_code == 200


def test_cors_allows_only_configured_origin() -> None:
    client, _, _ = make_client()
    trusted = client.options(
        "/api/health",
        headers={
            "Origin": "https://trusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    untrusted = client.options(
        "/api/health",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert trusted.headers["access-control-allow-origin"] == "https://trusted.example"
    assert "access-control-allow-origin" not in untrusted.headers
