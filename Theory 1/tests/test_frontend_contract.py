from __future__ import annotations

from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[1]
HTML = (PROJECT_DIR / "agent-frontend" / "index.html").read_text(encoding="utf-8")
CSS = (PROJECT_DIR / "agent-frontend" / "style.css").read_text(encoding="utf-8")


def test_model_text_is_rendered_as_text_not_raw_html() -> None:
    assert "dangerouslySetInnerHTML" not in HTML
    assert "white-space: pre-wrap" in CSS


def test_every_backend_final_status_has_a_visible_label() -> None:
    for status in (
        "completed",
        "failed",
        "blocked",
    ):
        assert status in HTML
    assert "incomplete" not in HTML
    assert "confirmation_required" not in HTML


def test_runtime_request_and_trace_controls_are_present() -> None:
    assert 'fetch("/api/health")' in HTML
    assert "runtime-mode" in HTML
    assert "request-id" in HTML
    assert "downloadTrace" in HTML
    assert 'fetch(`/api/trace/${lastRequestId}`)' in HTML


def test_chat_and_chaos_requests_use_one_session_id() -> None:
    assert "sessionId" in HTML
    assert "session_id: sessionId" in HTML
    assert 'fetch(`/api/chaos/status?session_id=${sessionId}`)' in HTML


def test_demo_presets_cover_success_recovery_failure_security_and_clarification() -> None:
    for label in (
        "Multi-tool Success",
        "Transient Retry",
        "Persistent Failure",
        "Security Block",
        "Clarification",
    ):
        assert label in HTML


def test_trace_uses_decision_summary_not_hidden_chain_of_thought() -> None:
    assert 'step.type === "decision"' in HTML
    assert "Decision → Action → Observation" in HTML


def test_api_key_control_is_page_local_and_never_persisted() -> None:
    assert 'type="password"' in HTML
    assert 'autoComplete="off"' in HTML
    assert "Enable for this page" in HTML
    assert "Clear key" in HTML
    assert "activeApiKey" in HTML
    assert '"X-DeepSeek-API-Key": activeApiKey' in HTML
    assert "localStorage" not in HTML
    assert "sessionStorage" not in HTML
    assert "document.cookie" not in HTML


def test_key_header_is_sent_only_when_a_page_key_is_active() -> None:
    assert "...(activeApiKey ?" in HTML
    assert '"X-DeepSeek-API-Key": activeApiKey' in HTML
    assert 'setActiveApiKey("")' in HTML
    assert "Page refresh clears the key" in HTML
