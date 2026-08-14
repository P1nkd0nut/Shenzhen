from __future__ import annotations

import importlib
import os

import pytest


LIVE_ENABLED = (
    os.getenv("RUN_LIVE_TESTS") == "1" and bool(os.getenv("DEEPSEEK_API_KEY"))
)


@pytest.mark.live
@pytest.mark.skipif(
    not LIVE_ENABLED,
    reason="set RUN_LIVE_TESTS=1 and DEEPSEEK_API_KEY to run the paid smoke test",
)
def test_real_deepseek_selects_and_uses_inventory_tool() -> None:
    agent_module = importlib.import_module("agent-backend.agent")
    llm_module = importlib.import_module("agent-backend.llm_client")
    storage_module = importlib.import_module("agent-backend.storage")
    executor_module = importlib.import_module("agent-backend.tool_executor")

    runtime = llm_module.DeepSeekClient(timeout_seconds=60)
    agent = agent_module.ReActAgent(
        runtime,
        executor_module.build_default_executor(
            memory_store=storage_module.MemoryStore(defaults={"C1001": []}),
            ticket_store=storage_module.TicketStore(),
            audit_store=storage_module.AuditStore(),
        ),
        storage_module.SessionStore(),
    )

    events = list(
        agent.run_step_by_step(
            "Use the inventory tool to check P101 and report its availability.",
            session_id="live-smoke-session",
            request_id="live-smoke-request",
        )
    )
    action_names = [event["tool"] for event in events if event["type"] == "action"]
    final = [event for event in events if event["type"] == "final_answer"][-1]

    assert "query_inventory" in action_names
    assert final["status"] == "completed"
