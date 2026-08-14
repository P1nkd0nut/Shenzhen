"""HTTP layer. Transport only; decisions live in the runtime."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config.settings import WEB_ROOT
from app.runtime.orchestrator import RuntimeOrchestrator


class ChatRequest(BaseModel):
    user: str = Field(default="guest_user", description="Identifies the user making the request.")
    message: str = Field(min_length=1, max_length=12000, description="The user's query.")


class ChatResponse(BaseModel):
    skill: str
    status: str
    response: str
    request_id: str
    duration_seconds: float
    user: str
    role: str


def create_app(orchestrator: RuntimeOrchestrator | None = None) -> FastAPI:
    runtime = orchestrator or RuntimeOrchestrator()
    app = FastAPI(title="CampusBot Agent Harness", version="1.0.0")
    app.mount("/static", StaticFiles(directory=WEB_ROOT), name="static")

    @app.get("/", include_in_schema=False)
    def home() -> FileResponse:
        return FileResponse(WEB_ROOT / "index.html")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/skills")
    def skills() -> dict[str, str]:
        return runtime.router.registry()

    @app.post("/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        if not request.message.strip():
            raise HTTPException(status_code=400, detail="Message cannot be empty.")
        return ChatResponse(**runtime.process_request(request.message, request.user))

    return app
