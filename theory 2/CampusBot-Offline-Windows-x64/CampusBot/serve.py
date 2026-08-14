from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import os
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Import our modular Agent Harness components
from app.runtime.orchestrator import RuntimeOrchestrator

ROOT = Path(__file__).resolve().parent
WEB_ROOT = ROOT / "web"

# Instantiate the orchestrator
orchestrator = RuntimeOrchestrator()

# Define request & response schemas for the new structured REST contract (Bonus 1)
class ChatRequest(BaseModel):
    user: str = Field(default="guest_user", description="Identifies the user making the request.")
    message: str = Field(min_length=1, max_length=12000, description="The user's query.")

class ChatResponse(BaseModel):
    skill: str = Field(description="The skill or skill combination that processed the request.")
    status: str = Field(description="Status of the request (e.g. success, blocked, denied, error).")
    response: str = Field(description="The generated response text.")
    request_id: str = Field(description="A unique request identifier for auditing and tracing.")
    duration_seconds: float = Field(description="Processing duration in seconds.")
    user: str = Field(description="Resolved username.")
    role: str = Field(description="Resolved user role.")

app = FastAPI(title="CampusBot Agent Harness", version="1.0.0")
app.mount("/static", StaticFiles(directory=WEB_ROOT), name="static")

@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(WEB_ROOT / "index.html")

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    
    # Process the request through the orchestrator
    result = orchestrator.process_request(
        message=request.message,
        user=request.user
    )
    return ChatResponse(**result)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
