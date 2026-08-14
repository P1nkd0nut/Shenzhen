from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Mapping
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .agent import ReActAgent
from .llm_client import DeepSeekClient, DemoLLM, LLMClient
from .storage import (
    AuditStore,
    FailureInjector,
    MemoryStore,
    SessionStore,
    TicketStore,
    redact,
)
from .tool_executor import ExecutionContext, ToolExecutor, build_default_executor


PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
FRONTEND_DIR = PROJECT_DIR / "agent-frontend"
PUBLIC_ROLE = "sales"
load_dotenv(PROJECT_DIR / ".env")


@dataclass(frozen=True)
class AppSettings:
    mode: str = "demo"
    allowed_origins: tuple[str, ...] = (
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    )
    memory_file: str | Path | None = "runtime/customer_memories.json"
    audit_file: str | Path | None = "runtime/audit.jsonl"
    max_iterations: int = 8
    max_tool_calls: int = 10

    @classmethod
    def from_env(cls) -> "AppSettings":
        origins = tuple(
            origin.strip()
            for origin in os.getenv(
                "ALLOWED_ORIGINS",
                "http://127.0.0.1:8000,http://localhost:8000",
            ).split(",")
            if origin.strip()
        )
        return cls(
            mode=os.getenv("AGENT_MODE", "demo").strip().lower(),
            allowed_origins=origins,
            memory_file=os.getenv("MEMORY_FILE", "runtime/customer_memories.json")
            or None,
            audit_file=os.getenv("AUDIT_FILE", "runtime/audit.jsonl") or None,
            max_iterations=int(os.getenv("MAX_AGENT_ITERATIONS", "8")),
            max_tool_calls=int(os.getenv("MAX_TOOL_CALLS", "10")),
        )


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ChatRequest(APIModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str = Field(default_factory=lambda: uuid4().hex, min_length=1)
    request_id: str = Field(default_factory=lambda: uuid4().hex, min_length=1)
    confirmed: bool = False


class RunToolRequest(APIModel):
    tool_name: str = Field(min_length=1)
    arguments: dict[str, Any]
    session_id: str = Field(default_factory=lambda: uuid4().hex, min_length=1)
    request_id: str = Field(default_factory=lambda: uuid4().hex, min_length=1)
    confirmed: bool = False


class ErrorInjectionRequest(APIModel):
    session_id: str = Field(min_length=1)
    tool_name: str = Field(min_length=1)
    error_type: Literal["timeout", "auth_error", "db_error"] | None = None
    mode: Literal["next", "persistent", "clear"] = "next"
    count: int = Field(default=1, ge=1, le=10)

    @model_validator(mode="after")
    def require_error_for_failure_mode(self) -> "ErrorInjectionRequest":
        if self.mode != "clear" and self.error_type is None:
            raise ValueError("error_type is required unless mode is clear")
        return self


HTTP_STATUS_BY_ERROR = {
    "tool_not_found": 404,
    "validation_error": 422,
    "business_error": 422,
    "permission_denied": 403,
    "confirmation_required": 409,
    "timeout": 504,
    "system_error": 500,
}


def _resolved_file(value: str | Path | None) -> Path | None:
    if value is None:
        return None
    path = Path(value)
    return path if path.is_absolute() else PROJECT_DIR / path


def _runtime_for(settings: AppSettings) -> LLMClient:
    if settings.mode == "demo":
        return DemoLLM()
    if settings.mode == "llm":
        return DeepSeekClient()
    raise ValueError("AGENT_MODE must be either 'demo' or 'llm'")


def _get_store(
    stores: Mapping[str, Any],
    name: str,
    factory,
):
    return stores[name] if name in stores else factory()


def create_app(
    settings: AppSettings | None = None,
    runtime: LLMClient | None = None,
    stores: Mapping[str, Any] | None = None,
) -> FastAPI:
    resolved_settings = settings or AppSettings.from_env()
    provided_stores = stores or {}

    sessions = _get_store(provided_stores, "sessions", SessionStore)
    memories = _get_store(
        provided_stores,
        "memories",
        lambda: MemoryStore(
            _resolved_file(resolved_settings.memory_file),
            defaults={
                "C1001": [
                    "Prefers email receipts.",
                    "Requires 34-inch monitors for developers.",
                ],
                "C1002": ["Likes high priority support."],
            },
        ),
    )
    tickets = _get_store(provided_stores, "tickets", TicketStore)
    audit = _get_store(
        provided_stores,
        "audit",
        lambda: AuditStore(_resolved_file(resolved_settings.audit_file)),
    )
    failures = _get_store(provided_stores, "failures", FailureInjector)
    active_runtime = runtime or _runtime_for(resolved_settings)
    executor: ToolExecutor = build_default_executor(
        memory_store=memories,
        ticket_store=tickets,
        failure_injector=failures,
        audit_store=audit,
    )
    agent = ReActAgent(
        active_runtime,
        executor,
        sessions,
        max_iterations=resolved_settings.max_iterations,
        max_tool_calls=resolved_settings.max_tool_calls,
    )

    app = FastAPI(title="Reliable ReAct Agent", version="2.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved_settings.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-DeepSeek-API-Key"],
    )
    app.state.settings = resolved_settings
    app.state.runtime = active_runtime
    app.state.agent = agent
    app.state.executor = executor
    app.state.sessions = sessions
    app.state.audit_store = audit
    app.state.failure_injector = failures
    app.state.ticket_store = tickets

    def request_agent(api_key: str | None) -> ReActAgent:
        if not api_key or not api_key.strip():
            return agent
        return ReActAgent(
            DeepSeekClient(api_key=api_key.strip()),
            executor,
            sessions,
            max_iterations=resolved_settings.max_iterations,
            max_tool_calls=resolved_settings.max_tool_calls,
        )

    @app.get("/", response_class=HTMLResponse)
    def read_root() -> HTMLResponse:
        try:
            return HTMLResponse((FRONTEND_DIR / "index.html").read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail="index.html not found") from exc

    @app.get("/style.css")
    def read_style() -> Response:
        try:
            content = (FRONTEND_DIR / "style.css").read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail="style.css not found") from exc
        return Response(content=content, media_type="text/css")

    @app.get("/api/health")
    def health_check() -> dict[str, str]:
        return {
            "status": "healthy",
            "service": "react-agent-backend",
            "mode": getattr(active_runtime, "mode", "unknown"),
        }

    @app.get("/api/tools")
    def get_tools() -> dict[str, list[dict[str, Any]]]:
        return {"tools": executor.tool_schemas()}

    @app.post("/api/chat")
    def chat_stream(
        request: ChatRequest,
        deepseek_api_key: str | None = Header(
            default=None,
            alias="X-DeepSeek-API-Key",
        ),
    ) -> StreamingResponse:
        def event_generator():
            active_agent = request_agent(deepseek_api_key)
            for event in active_agent.run_step_by_step(
                request.message,
                session_id=request.session_id,
                request_id=request.request_id,
                role=PUBLIC_ROLE,
                confirmed=request.confirmed,
            ):
                safe_event = redact(event)
                audit.record(safe_event)
                yield f"data: {json.dumps(safe_event, ensure_ascii=False, default=str)}\n\n"

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    @app.post("/api/run-tool")
    def run_tool(request: RunToolRequest) -> JSONResponse:
        result = executor.execute(
            request.tool_name,
            request.arguments,
            ExecutionContext(
                session_id=request.session_id,
                role=PUBLIC_ROLE,
                confirmed=request.confirmed,
                request_id=request.request_id,
            ),
        )
        status_code = 200 if result.ok else HTTP_STATUS_BY_ERROR.get(
            result.error_code or "system_error", 500
        )
        return JSONResponse(
            status_code=status_code,
            content=redact(result.model_dump(mode="json")),
        )

    @app.get("/api/trace/{request_id}")
    def get_trace(request_id: str) -> dict[str, Any]:
        events = audit.for_request(request_id)
        if not events:
            raise HTTPException(status_code=404, detail="Trace not found")
        return redact({"request_id": request_id, "events": events})

    @app.get("/api/chaos/status")
    def get_chaos_status(
        session_id: str = Query(min_length=1),
    ) -> dict[str, Any]:
        return {
            "session_id": session_id,
            "active_errors": failures.status(session_id),
        }

    @app.post("/api/chaos/toggle")
    def toggle_chaos(request: ErrorInjectionRequest) -> dict[str, Any]:
        if request.tool_name not in executor.definitions:
            raise HTTPException(status_code=404, detail="Tool not found")
        if request.mode == "clear":
            failures.clear(request.session_id, request.tool_name)
        elif request.mode == "persistent":
            failures.set_persistent(
                request.session_id,
                request.tool_name,
                request.error_type or "timeout",
            )
        else:
            failures.fail_next(
                request.session_id,
                request.tool_name,
                request.error_type or "timeout",
                count=request.count,
            )
        return {
            "session_id": request.session_id,
            "active_errors": failures.status(request.session_id),
        }

    return app


app = create_app()
