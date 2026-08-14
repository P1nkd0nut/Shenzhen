import json
import os
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, HTMLResponse
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
from .tools import TOOLS_REGISTRY, TOOLS_METADATA, active_errors, set_injected_error
from .agent import ReActAgent

app = FastAPI(title="ReAct Agent Backend Dashboard", version="1.0.0")

# Resolve directories dynamically
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(os.path.dirname(CURRENT_DIR), "agent-frontend")

@app.get("/", response_class=HTMLResponse)
def read_root():
    """Serves the main React application dashboard."""
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    try:
        with open(index_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read(), status_code=200)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="index.html not found on server.")

@app.get("/style.css")
def read_style():
    """Serves the custom stylesheet for the dashboard."""
    style_path = os.path.join(FRONTEND_DIR, "style.css")
    try:
        with open(style_path, "r", encoding="utf-8") as f:
            return Response(content=f.read(), media_type="text/css")
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="style.css not found on server.")


# Enable CORS for frontend development server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

agent = ReActAgent()

class ChatRequest(BaseModel):
    message: str

class RunToolRequest(BaseModel):
    tool_name: str
    arguments: Dict[str, Any]

class ErrorInjectionRequest(BaseModel):
    tool_name: str
    error_type: Optional[str] # e.g. "timeout", "db_error", "auth_error", "calculation_error" or None

@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": "react-agent-backend"}

@app.get("/api/tools")
def get_tools():
    """Retrieve metadata schemas for all registered tools."""
    return {"tools": TOOLS_METADATA}

@app.post("/api/chat")
def chat_stream(request: ChatRequest):
    """
    Streams the ReAct loop step-by-step (Thought -> Action -> Observation -> Final Answer)
    using Server-Sent Events (SSE).
    """
    def event_generator():
        for step in agent.run_step_by_step(request.message):
            yield f"data: {json.dumps(step)}\n\n"
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.post("/api/run-tool")
def run_tool(request: RunToolRequest):
    """Executes a single tool directly with arguments (Tool call demo)."""
    tool_name = request.tool_name
    if tool_name not in TOOLS_REGISTRY:
        raise HTTPException(status_code=400, detail=f"Tool '{tool_name}' not found.")
    
    try:
        tool_func = TOOLS_REGISTRY[tool_name]
        result = tool_func(**request.arguments)
        return {"status": "success", "result": result}
    except Exception as e:
        return {
            "status": "error",
            "error_class": e.__class__.__name__,
            "message": str(e)
        }

@app.get("/api/chaos/status")
def get_chaos_status():
    """Get currently active simulated errors."""
    return {"active_errors": active_errors}

@app.post("/api/chaos/toggle")
def toggle_chaos(request: ErrorInjectionRequest):
    """Inject/remove simulated errors in tools (Error handling demo)."""
    tool_name = request.tool_name
    if tool_name not in active_errors:
        raise HTTPException(status_code=400, detail=f"Invalid tool name '{tool_name}'.")
    
    set_injected_error(tool_name, request.error_type)
    return {
        "message": f"Simulated error '{request.error_type}' set for tool '{tool_name}'",
        "active_errors": active_errors
    }
