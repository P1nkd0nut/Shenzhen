# Assignment 1 Qualification Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the four confirmed blockers and add a browser-only, request-scoped DeepSeek API key input without modifying the assignment report.

**Architecture:** Keep the existing FastAPI, React UMD, and ReAct structure. Add a request-scoped DeepSeek runtime selected by an optional header, explicitly disable DeepSeek V4 thinking, track unresolved tool errors inside the Agent, and reject credentials at the memory persistence boundary. The browser holds an activated key only in React state and never uses a persistence API.

**Tech Stack:** Python 3.11+, FastAPI, Pydantic v2, OpenAI Python SDK against DeepSeek, pytest, React 18 UMD, plain CSS, Windows batch scripts.

## Global Constraints

- Do not modify `Theory 1/report.md` or member-contribution content.
- Never place an API key in source, test literals, shell commands, logs, traces, runtime files, archives, or commit messages.
- Construct synthetic test credentials at runtime, for example `"sk-" + ("SYNTHETIC" * 4)`, so the source archive contains no credential-shaped literal.
- Browser-supplied keys exist only in React state and a single request header; do not use `localStorage`, `sessionStorage`, cookies, `.env`, `app.state`, or a module global.
- Preserve deterministic demo mode when no request header or environment-configured LLM mode is present.
- Preserve the visible Decision → Action → Observation trace; do not expose hidden chain-of-thought.
- Use TDD for every behavior change: targeted test must fail before implementation and pass afterward.
- Keep the working tree on `feature/assignment1-high-score` and commit each independently testable task.

---

### Task 1: Make DeepSeek V4 Tool Calls Use Explicit Non-Thinking Mode

**Files:**
- Create: `Theory 1/tests/test_llm_client_protocol.py`
- Modify: `Theory 1/agent-backend/llm_client.py:102-141`

**Interfaces:**
- Consumes: `DeepSeekClient.next_turn(messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelTurn`.
- Produces: the same interface, with every SDK call containing `extra_body={"thinking": {"type": "disabled"}}`.

- [ ] **Step 1: Write the failing protocol test**

```python
from __future__ import annotations

import importlib
from types import SimpleNamespace


llm_module = importlib.import_module("agent-backend.llm_client")


def test_deepseek_v4_explicitly_disables_thinking_for_tool_calls() -> None:
    requests: list[dict] = []

    class Completions:
        def create(self, **kwargs):
            requests.append(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="Done", tool_calls=[]))]
            )

    client = llm_module.DeepSeekClient.__new__(llm_module.DeepSeekClient)
    client.model = "deepseek-v4-flash"
    client.client = SimpleNamespace(
        chat=SimpleNamespace(completions=Completions())
    )

    turn = client.next_turn(
        [{"role": "user", "content": "Check P101"}],
        [{"type": "function", "function": {"name": "query_inventory"}}],
    )

    assert turn.content == "Done"
    assert requests[0]["tool_choice"] == "auto"
    assert requests[0]["extra_body"] == {"thinking": {"type": "disabled"}}
```

- [ ] **Step 2: Run the test and verify the protocol gap**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q 'Theory 1/tests/test_llm_client_protocol.py'
```

Expected: FAIL with a missing `extra_body` key.

- [ ] **Step 3: Add the minimal DeepSeek request option**

Change the SDK call in `DeepSeekClient.next_turn()` to:

```python
response = self.client.chat.completions.create(
    model=self.model,
    messages=messages,
    tools=tools,
    tool_choice="auto",
    extra_body={"thinking": {"type": "disabled"}},
)
```

- [ ] **Step 4: Run the targeted protocol test**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q 'Theory 1/tests/test_llm_client_protocol.py'
```

Expected: PASS.

- [ ] **Step 5: Commit the protocol fix**

```bash
git add 'Theory 1/agent-backend/llm_client.py' 'Theory 1/tests/test_llm_client_protocol.py'
git commit -m 'fix: align DeepSeek V4 tool-call protocol'
```

---

### Task 2: Add a Request-Scoped API Key Backend Path

**Files:**
- Modify: `Theory 1/agent-backend/main.py:10-18,136-239`
- Modify: `Theory 1/tests/test_api.py`

**Interfaces:**
- Consumes: optional HTTP header `X-DeepSeek-API-Key` on `POST /api/chat`.
- Produces: `request_agent(api_key: str | None) -> ReActAgent`, returning the existing Agent when no key is supplied and a request-scoped LLM Agent otherwise.
- Preserves: the existing `ChatRequest` JSON schema and SSE response format.

- [ ] **Step 1: Write failing request-scope and non-persistence tests**

Add tests that patch only the DeepSeek constructor and never call the network:

```python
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
            return llm_module.ModelTurn(content="Request-scoped LLM completed.")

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
```

- [ ] **Step 2: Run both tests and verify the header is ignored**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q \
  'Theory 1/tests/test_api.py::test_chat_header_uses_request_scoped_deepseek_without_persisting_key' \
  'Theory 1/tests/test_api.py::test_chat_without_key_header_preserves_default_runtime'
```

Expected: the header test FAILS because the existing route always uses the default Agent.

- [ ] **Step 3: Implement request-scoped runtime selection**

Import `Header` from FastAPI. Inside `create_app()`, add:

```python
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
```

Change the chat route signature and generator selection to:

```python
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
```

Add `"X-DeepSeek-API-Key"` to `allow_headers` without changing allowed origins.

- [ ] **Step 4: Run API tests**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q 'Theory 1/tests/test_api.py'
```

Expected: all API tests PASS, and the synthetic key is absent from response text and `app.state`.

- [ ] **Step 5: Commit the request-scoped backend**

```bash
git add 'Theory 1/agent-backend/main.py' 'Theory 1/tests/test_api.py'
git commit -m 'feat: accept request-scoped DeepSeek keys'
```

---

### Task 3: Add the Browser-Only API Key Control

**Files:**
- Modify: `Theory 1/agent-frontend/index.html`
- Modify: `Theory 1/agent-frontend/style.css`
- Modify: `Theory 1/tests/test_frontend_contract.py`

**Interfaces:**
- Consumes: the backend `X-DeepSeek-API-Key` header from Task 2.
- Produces: React states `apiKeyDraft: string` and `activeApiKey: string`, plus `activateApiKey()` and `clearApiKey()` handlers.

- [ ] **Step 1: Write failing frontend contract tests**

```python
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
    assert "setActiveApiKey(\"\")" in HTML
    assert "Page refresh clears the key" in HTML
```

- [ ] **Step 2: Run frontend tests and verify the control is absent**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q 'Theory 1/tests/test_frontend_contract.py'
```

Expected: both new tests FAIL.

- [ ] **Step 3: Implement React state, conditional header, and controls**

Add these states and handlers inside `App()`:

```jsx
const [apiKeyDraft, setApiKeyDraft] = useState("");
const [activeApiKey, setActiveApiKey] = useState("");

const activateApiKey = () => {
    const normalized = apiKeyDraft.trim();
    if (!normalized) return;
    setActiveApiKey(normalized);
    setApiKeyDraft("");
};

const clearApiKey = () => {
    setApiKeyDraft("");
    setActiveApiKey("");
};
```

Change chat request headers to:

```jsx
headers: {
    "Content-Type": "application/json",
    ...(activeApiKey ? { "X-DeepSeek-API-Key": activeApiKey } : {})
},
```

Add a visible key panel below the header:

```jsx
<section className="api-key-panel" aria-label="DeepSeek API key configuration">
    <div>
        <strong>DeepSeek API Key</strong>
        <p>Held only in this browser page. Page refresh clears the key.</p>
    </div>
    <label className="sr-only" htmlFor="deepseek-api-key">DeepSeek API Key</label>
    <input
        id="deepseek-api-key"
        type="password"
        autoComplete="off"
        value={apiKeyDraft}
        onChange={event => setApiKeyDraft(event.target.value)}
        placeholder="Enter your own key"
    />
    <button className="btn-primary" onClick={activateApiKey} disabled={!apiKeyDraft.trim()}>
        Enable for this page
    </button>
    <button className="btn-secondary" onClick={clearApiKey} disabled={!activeApiKey && !apiKeyDraft}>
        Clear key
    </button>
    <span className={`key-status ${activeApiKey ? "configured" : ""}`}>
        {activeApiKey ? "Configured for this page" : "Not configured"}
    </span>
</section>
```

Add responsive CSS for `.api-key-panel`, `.api-key-panel input`, `.key-status`,
`.key-status.configured`, and `.sr-only`. Do not add a web-storage call or show
any part of the active key.

- [ ] **Step 4: Run frontend and API tests**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q \
  'Theory 1/tests/test_frontend_contract.py' \
  'Theory 1/tests/test_api.py'
```

Expected: all selected tests PASS.

- [ ] **Step 5: Commit the browser key control**

```bash
git add 'Theory 1/agent-frontend/index.html' \
  'Theory 1/agent-frontend/style.css' \
  'Theory 1/tests/test_frontend_contract.py'
git commit -m 'feat: add ephemeral browser API key control'
```

---

### Task 4: Restore `.env` Precedence in the Windows Launcher

**Files:**
- Modify: `Theory 1/Start.cmd:23-27`
- Modify: `Theory 1/tests/test_delivery_scripts.py:19-25`

**Interfaces:**
- Consumes: `AGENT_MODE` from the parent environment or `.env` loaded by Python.
- Produces: no launcher-defined `AGENT_MODE`; the existing `AppSettings.from_env()` default remains authoritative.

- [ ] **Step 1: Replace the static test with the intended behavior**

```python
def test_windows_start_script_leaves_runtime_mode_to_python_configuration() -> None:
    script = (PROJECT_DIR / "Start.cmd").read_text(encoding="utf-8")

    assert 'cd /d "%~dp0"' in script
    assert "set AGENT_MODE=" not in script
    assert "if not defined AGENT_MODE" not in script
    assert "Runtime mode is loaded from environment or .env" in script
    assert "-m uvicorn agent-backend.main:app" in script
    assert "--host 127.0.0.1 --port 8000" in script
```

- [ ] **Step 2: Run the launcher test and verify it fails on the forced demo line**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q \
  'Theory 1/tests/test_delivery_scripts.py::test_windows_start_script_leaves_runtime_mode_to_python_configuration'
```

Expected: FAIL because `Start.cmd` currently sets `AGENT_MODE=demo`.

- [ ] **Step 3: Remove the batch override**

Delete:

```bat
if not defined AGENT_MODE set AGENT_MODE=demo
```

Replace the mode echo with:

```bat
echo [Start] Runtime mode is loaded from environment or .env; default: demo.
```

Leave the uvicorn command unchanged.

- [ ] **Step 4: Run delivery-script tests**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q 'Theory 1/tests/test_delivery_scripts.py'
```

Expected: all delivery-script tests PASS.

- [ ] **Step 5: Commit the Windows startup fix**

```bash
git add 'Theory 1/Start.cmd' 'Theory 1/tests/test_delivery_scripts.py'
git commit -m 'fix: preserve dotenv runtime selection on Windows'
```

---

### Task 5: Prevent Unresolved Tool Errors from Becoming `completed`

**Files:**
- Modify: `Theory 1/agent-backend/agent.py:40-231`
- Modify: `Theory 1/tests/test_agent_loop.py`
- Modify: `Theory 1/tests/test_demo_scenarios.py`

**Interfaces:**
- Produces: `ReActAgent._operation_key(name: str, arguments: dict[str, Any]) -> str`.
- Produces: `ReActAgent._content_with_unresolved_errors(content: str, errors: list[dict[str, str]]) -> str`.
- Changes: unresolved `business_error` and `validation_error` yield final status `incomplete`; resolved operations may still yield `completed`.

- [ ] **Step 1: Add failing final-status regression tests**

Add an Agent recovery test:

```python
def test_corrected_operation_clears_its_validation_error() -> None:
    turns = [
        llm_module.ModelTurn(
            tool_calls=(tool_call("bad", "query_inventory", {"product_id": 101}),)
        ),
        llm_module.ModelTurn(
            tool_calls=(tool_call("fixed", "query_inventory", {"product_id": "P101"}),)
        ),
        llm_module.ModelTurn(content="P101 is available."),
    ]
    agent, _, _ = make_agent(turns)

    events = list(
        agent.run_step_by_step(
            "Check P101",
            session_id="recovery-session",
            request_id="recovery-request",
        )
    )

    assert final_event(events)["status"] == "completed"
```

Change the existing malformed-only test to expect `incomplete`, and add:

```python
def test_unresolved_business_error_is_incomplete_and_visible() -> None:
    agent, _, _ = make_agent(
        [
            llm_module.ModelTurn(
                tool_calls=(
                    tool_call("missing", "query_inventory", {"product_id": "P999"}),
                    tool_call("known", "query_inventory", {"product_id": "P101"}),
                )
            ),
            llm_module.ModelTurn(content="P101 has 20 units available."),
        ]
    )

    events = list(
        agent.run_step_by_step(
            "Check P999 and P101",
            session_id="mixed-session",
            request_id="mixed-request",
        )
    )
    final = final_event(events)

    assert final["status"] == "incomplete"
    assert "P101 has 20 units" in final["content"]
    assert "P999" in final["content"]
    assert "business_error" in final["content"]
```

Add a deterministic HTTP scenario for `Quote 5 units of P103 for C1001` that
asserts `incomplete` and the inventory shortage message.

- [ ] **Step 2: Run the three status tests and verify current false success**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q \
  'Theory 1/tests/test_agent_loop.py::test_malformed_tool_argument_is_observed_and_agent_can_recover' \
  'Theory 1/tests/test_agent_loop.py::test_corrected_operation_clears_its_validation_error' \
  'Theory 1/tests/test_agent_loop.py::test_unresolved_business_error_is_incomplete_and_visible'
```

Expected: the malformed-only and mixed-error assertions FAIL under the current unconditional `completed` path.

- [ ] **Step 3: Track unresolved errors by canonical operation key**

Initialize this before the loop:

```python
unresolved_errors: dict[str, dict[str, str]] = {}
```

For each tool call, compute `operation_key = self._operation_key(call.name, call.arguments)`.
After execution:

```python
if result.ok:
    unresolved_errors.pop(operation_key, None)
elif result.error_code in {"business_error", "validation_error"}:
    unresolved_errors[operation_key] = {
        "tool": call.name,
        "error_code": result.error_code,
        "message": result.message or "Tool operation did not complete.",
    }
```

Implement stable canonicalization:

```python
@staticmethod
def _operation_key(name: str, arguments: dict[str, Any]) -> str:
    def normalize(value: Any, field_name: str | None = None) -> Any:
        if field_name in {"product_id", "customer_id"}:
            prefix = "P" if field_name == "product_id" else "C"
            text = str(value).strip().upper()
            digits = text.removeprefix(prefix)
            return f"{prefix}{digits}" if digits.isdigit() else text
        if isinstance(value, dict):
            return {key: normalize(item, key) for key, item in sorted(value.items())}
        if isinstance(value, list):
            return [normalize(item) for item in value]
        return value

    normalized = normalize(arguments)
    return f"{name}:{json.dumps(normalized, ensure_ascii=False, sort_keys=True, default=str)}"
```

Before the existing no-tool final response, select:

```python
if unresolved_errors:
    yield self._final(
        status="incomplete",
        content=self._content_with_unresolved_errors(
            turn.content,
            list(unresolved_errors.values()),
        ),
        request_id=resolved_request_id,
        session_id=session_id,
        mode=mode,
    )
    return
```

Implement the content helper with one bullet per error:

```python
@staticmethod
def _content_with_unresolved_errors(
    content: str,
    errors: list[dict[str, str]],
) -> str:
    lines = [content.strip(), "", "Unresolved tool errors:"]
    lines.extend(
        f"- {item['tool']} ({item['error_code']}): {item['message']}"
        for item in errors
    )
    return "\n".join(lines)
```

- [ ] **Step 4: Run Agent and demo scenario tests**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q \
  'Theory 1/tests/test_agent_loop.py' \
  'Theory 1/tests/test_demo_scenarios.py'
```

Expected: all selected tests PASS; unresolved errors are `incomplete`, and a corrected equivalent operation is `completed`.

- [ ] **Step 5: Commit final-status semantics**

```bash
git add 'Theory 1/agent-backend/agent.py' \
  'Theory 1/tests/test_agent_loop.py' \
  'Theory 1/tests/test_demo_scenarios.py'
git commit -m 'fix: keep unresolved tool errors out of completed state'
```

---

### Task 6: Block Credential Persistence and Redact Session History

**Files:**
- Modify: `Theory 1/agent-backend/storage.py:12-110`
- Modify: `Theory 1/agent-backend/agent.py:9-12,59-75,199-221,233-251`
- Modify: `Theory 1/tests/test_storage_and_retries.py`
- Modify: `Theory 1/tests/test_api.py`

**Interfaces:**
- Produces: `contains_secret(value: Any) -> bool` in `storage.py`.
- Changes: `MemoryStore.remember()` raises a generic `ValueError` before changing memory when the fact contains a credential.
- Changes: Agent input policy blocks credential-bearing prompts and `_final()` returns and stores redacted content.

- [ ] **Step 1: Write failing persistence and session-safety tests**

```python
def test_memory_store_rejects_credentials_before_writing(tmp_path: Path) -> None:
    secret = "sk-" + ("SYNTHETIC" * 4)
    path = tmp_path / "memories.json"
    memories = storage_module.MemoryStore(path, defaults={"C1001": []})

    with pytest.raises(ValueError, match="Sensitive credentials cannot be stored"):
        memories.remember("C1001", f"api_key={secret}")

    assert secret not in str(memories.fetch("C1001"))
    assert not path.exists() or secret not in path.read_text(encoding="utf-8")


def test_direct_memory_tool_never_persists_a_credential(tmp_path: Path) -> None:
    secret = "sk-" + ("D" * 32)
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
            "arguments": {"customer_id": "C1001", "fact": f"token={secret}"},
            "session_id": "credential-session",
            "request_id": "credential-request",
            "confirmed": True,
        },
    )

    assert response.status_code == 422
    assert response.json()["ok"] is False
    assert secret not in response.text
    assert not memory_file.exists() or secret not in memory_file.read_text(encoding="utf-8")
```

Add an Agent test with a credential-bearing prompt and assert the final status is `blocked`, the runtime receives no calls, session history is empty, and the secret is absent from all events.

- [ ] **Step 2: Run the security tests and verify raw persistence**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q \
  'Theory 1/tests/test_storage_and_retries.py::test_memory_store_rejects_credentials_before_writing' \
  'Theory 1/tests/test_api.py::test_direct_memory_tool_never_persists_a_credential'
```

Expected: FAIL because `MemoryStore.remember()` currently writes the raw value.

- [ ] **Step 3: Add recursive detection and persistence guard**

Add to `storage.py`:

```python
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
```

At the beginning of `MemoryStore.remember()`, after the empty-value check, add:

```python
if contains_secret(fact):
    raise ValueError("Sensitive credentials cannot be stored in customer memory.")
```

Import `contains_secret` and `redact` into `agent.py`. Add
`contains_secret(prompt)` to `_violates_input_policy()`. Store redacted user
messages. In `_final()`, create `safe_content = str(redact(content))`, store
`safe_content`, and return `safe_content` in the event.

- [ ] **Step 4: Run storage, API, Agent, and redaction tests**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q \
  'Theory 1/tests/test_storage_and_retries.py' \
  'Theory 1/tests/test_api.py' \
  'Theory 1/tests/test_agent_loop.py'
```

Expected: all selected tests PASS; the synthetic credential is absent from response, session history, and disk.

- [ ] **Step 5: Commit persistence protection**

```bash
git add 'Theory 1/agent-backend/storage.py' \
  'Theory 1/agent-backend/agent.py' \
  'Theory 1/tests/test_storage_and_retries.py' \
  'Theory 1/tests/test_api.py'
git commit -m 'fix: reject credentials before persistence'
```

---

### Task 7: Update User Instructions and Qualify the Submission Package

**Files:**
- Modify: `Theory 1/README.md`
- Modify: `Theory 1/tests/test_submission_contract.py`
- Delete generated local file if present: `Theory 1/runtime/audit.jsonl`
- Rebuild ignored artifact: `Theory 1/dist/assignment1_submission.zip`

**Interfaces:**
- Documents: demo mode, browser key mode, `.env` LLM mode, clearing behavior, and live-test opt-in.
- Preserves: report content byte-for-byte from commit `e998c08`.

- [ ] **Step 1: Write failing README and archive contracts**

Extend the README contract to require these exact concepts:

```python
assert "Enable for this page" in readme
assert "X-DeepSeek-API-Key" in readme
assert "not stored" in readme.lower()
assert "page refresh" in readme.lower()
assert "Start.cmd does not override" in readme
```

Retain the existing archive scan for `rb"sk-[A-Za-z0-9_-]{20,}"` and add
assertions that the frontend and protocol test files are included in the ZIP.

- [ ] **Step 2: Run the submission contract and verify documentation gaps**

Run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q 'Theory 1/tests/test_submission_contract.py'
```

Expected: FAIL on the new README requirements.

- [ ] **Step 3: Update README without touching the report**

Document these two supported real-model paths:

1. Start in demo mode, enter a personal key in the dashboard, and click
   **Enable for this page**. Explain that the key is sent as
   `X-DeepSeek-API-Key`, is not stored, and page refresh or **Clear key** removes
   it.
2. For local development only, use `.env` with `AGENT_MODE=llm` and
   `DEEPSEEK_API_KEY`; state that `Start.cmd` does not override environment or
   `.env` settings.

Describe unresolved business errors as `incomplete`. Do not add the user's key,
a key fragment, or any report/member-contribution text.

- [ ] **Step 4: Clear generated runtime state and run local qualification**

Delete only the ignored generated file `Theory 1/runtime/audit.jsonl` if it
exists. Then run:

```bash
git diff --check
'Theory 1/.venv/bin/python' -m compileall -q 'Theory 1/agent-backend'
'Theory 1/.venv/bin/python' -m pip check
'Theory 1/.venv/bin/python' -m pytest -q
'Theory 1/.venv/bin/python' 'Theory 1/package_submission.py'
```

Expected: formatting, compilation, dependency, full test, and package build all
exit 0. The only permitted skip is the opt-in paid DeepSeek live test when
`RUN_LIVE_TESTS` and a key are not supplied.

- [ ] **Step 5: Scan tracked, runtime, and archive content without printing values**

Run filename-only and archive-member-only checks:

```bash
test -z "$(rg -l --hidden --glob '!.git/**' --glob '!*.pptx' --glob '!*.zip' \
  'sk-[A-Za-z0-9_-]{20,}' .)"
'Theory 1/.venv/bin/python' - <<'PY'
import re
import zipfile
from pathlib import Path

archive = Path('Theory 1/dist/assignment1_submission.zip')
pattern = re.compile(rb'sk-[A-Za-z0-9_-]{20,}')
with zipfile.ZipFile(archive) as package:
    offenders = [name for name in package.namelist() if pattern.search(package.read(name))]
assert offenders == [], offenders
print(f'archive_secret_scan=clean files={len(package.namelist())}')
PY
```

Expected: no matching filenames and `archive_secret_scan=clean`.

- [ ] **Step 6: Extract the package and run its complete tests**

Use `mktemp -d`, extract the ZIP there, install nothing outside the existing
environment, and run:

```bash
'Theory 1/.venv/bin/python' -m pytest -q '<temporary extraction>/Theory 1'
```

Expected: the same deterministic result as the working tree.

- [ ] **Step 7: Verify report immutability and commit qualification changes**

Run:

```bash
git diff e998c08 -- 'Theory 1/report.md'
```

Expected: no output. Then commit only the documented source and tests; the ZIP
and runtime directory remain ignored:

```bash
git add 'Theory 1/README.md' 'Theory 1/tests/test_submission_contract.py'
git commit -m 'docs: explain secure runtime key setup'
```

---

### Task 8: Independent Review and Final Evidence Gate

**Files:**
- Review: all changes in `e998c08..HEAD`
- Do not modify: `Theory 1/report.md`

**Interfaces:**
- Produces: an independent review finding list and a final verification record.

- [ ] **Step 1: Request an independent code review**

Give the reviewer the design, this plan, base `e998c08`, and current HEAD. Ask
for Critical/Important findings on:

- secret lifetime and accidental persistence;
- DeepSeek V4 protocol correctness;
- request-scope isolation;
- unresolved-error identity and status semantics;
- Windows startup precedence;
- package completeness and test gaps.

- [ ] **Step 2: Resolve every valid Critical or Important finding with TDD**

For each accepted finding, add one targeted failing regression test, run it to
observe failure, make the smallest root-cause fix, rerun the targeted test, and
commit with a message naming the corrected behavior. Do not bundle unrelated
cleanup.

- [ ] **Step 3: Run the final evidence gate from a clean state**

Run:

```bash
git status --short
git diff --check origin/main...HEAD
'Theory 1/.venv/bin/python' -m compileall -q 'Theory 1/agent-backend'
'Theory 1/.venv/bin/python' -m pip check
'Theory 1/.venv/bin/python' -m pytest -q
'Theory 1/.venv/bin/python' 'Theory 1/package_submission.py'
git diff e998c08 -- 'Theory 1/report.md'
```

Expected: clean worktree, no diff-check errors, successful compilation and
dependency checks, full deterministic tests passing, package build exit 0, and
no report diff.

- [ ] **Step 4: Verify each original reproduction now has the required result**

Run focused tests proving:

- DeepSeek request includes `thinking.type=disabled`;
- `.env=llm` is not overridden by the launcher;
- low-stock quote and mixed inventory results are `incomplete`;
- corrected equivalent operation is `completed`;
- synthetic credential is absent from response, trace, session, disk, and ZIP;
- clearing the page key removes the conditional request header path.

Expected: every focused test exits 0 and no credential value is printed.
