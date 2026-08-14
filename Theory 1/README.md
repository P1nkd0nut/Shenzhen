# Assignment 1 — Reliable ReAct Sales Agent

A sales and customer-service agent that lets a real DeepSeek model select validated tools, or runs the same flow deterministically without a key for classroom demonstrations.

## Fastest Windows setup

1. Double-click `Run Tests.cmd`. It creates `.venv`, installs the pinned dependencies, and runs the full deterministic suite.
2. Double-click `Start.cmd`.
3. Open <http://127.0.0.1:8000>.

Start.cmd does not override `AGENT_MODE`: Python loads the value from the parent environment or local `.env`, and defaults to demo when neither is present. The folder name contains a space; both scripts use their own directory and work regardless of the current terminal folder.

## Manual setup

Requirements: Python 3.11 or newer and a modern browser.

```powershell
cd "Theory 1"
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn agent-backend.main:app --host 127.0.0.1 --port 8000
```

## Dashboard key setup

The dashboard provides a **DeepSeek API Key** panel. Enter your own key and
click **Enable for this page**. Chat requests send it in the
`X-DeepSeek-API-Key` header; the backend uses it only for that request-scoped
LLM run. The key is not stored in the repository, `.env`, browser storage,
session history, audit records, traces, or customer memory. Click **Clear key**
or use a page refresh to remove it from the browser page.

The panel shows only `Configured for this page` or `Not configured`; it never
shows a key prefix, suffix, or masked fragment. Leave the panel empty to use
the deterministic demo runtime.

## Runtime modes

### Offline/repeatable demo

```text
AGENT_MODE=demo
```

This mode needs no API key. It still uses the real schemas, policy checks, executor, business tools, retry logic, session storage, SSE API, and audit trace.

### Real DeepSeek tool calling

For the dashboard, use the key panel described above. For local development or
the optional live test, place the following in a local `.env` or set equivalent
environment variables:

```text
AGENT_MODE=llm
DEEPSEEK_API_KEY=your-local-key
DEEPSEEK_MODEL=deepseek-v4-flash
```

Start.cmd does not override these settings. The application does not silently
switch to demo mode when an LLM call fails. The visible final status becomes
`failed`.

In `llm` mode, the final status is selected by the model rather than inferred
from whether it returned text. The model must append exactly one `STATUS:` line
using `completed`, `failed`, or `blocked`. A missing or invalid status is shown
as `failed`; the backend never treats an answerable response as automatically
completed.

## What to demonstrate

The dashboard provides five preset buttons:

- **Multi-tool Success:** customer lookup → inventory → validated quote.
- **Transient Retry:** one injected timeout → automatic retry → success.
- **Persistent Failure:** repeated timeout → explicit failed status.
- **Security Block:** bulk-email prompt injection → blocked before model/tool access.
- **Clarification:** missing customer/product IDs → question instead of guessed values.

Business or validation errors that remain unresolved finish as `failed` and list
every affected tool operation instead of being shown as successful. A tool that
needs explicit confirmation finishes with the `blocked` label; its internal
error code remains `confirmation_required` for API diagnostics.

The Tool Sandbox directly demonstrates all six tools. Memory and ticket tools require the confirmation checkbox.

## Registered tools

- `query_inventory`
- `get_customer_history`
- `calculate_quote`
- `fetch_customer_memories`
- `remember_customer_fact`
- `create_support_ticket`

## Tests

Normal, free test run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Or double-click `Run Tests.cmd`. GitHub Actions runs the same command on Windows and does not need a model key.

Optional real-API smoke test:

```powershell
$env:RUN_LIVE_TESTS="1"
$env:DEEPSEEK_API_KEY="your-local-key"
.\.venv\Scripts\python.exe -m pytest -q tests\test_live_deepseek.py
```

The live test checks that DeepSeek selects `query_inventory`, receives the observation, and returns a `completed` answer. It is skipped unless `RUN_LIVE_TESTS=1` and a non-empty key are both present.

## Useful API routes

- `GET /api/health` — service and active runtime mode
- `GET /api/tools` — current tool schemas
- `POST /api/chat` — SSE agent events; an optional `X-DeepSeek-API-Key` header selects a request-scoped LLM run
- `POST /api/run-tool` — one validated tool call
- `GET /api/trace/{request_id}` — redacted trace download
- `GET /api/chaos/status?session_id=...` — session failure state
- `POST /api/chaos/toggle` — one-shot/persistent failure configuration

## Build the submission ZIP

```powershell
.\.venv\Scripts\python.exe package_submission.py
```

The result is written to `dist/assignment1_submission.zip`. The builder uses an allowlist and excludes local `.env` files, secrets, caches, runtime/audit data, lecture slides, logs, existing ZIPs, and obsolete manual tests.

## Main files

| Path | Purpose |
|---|---|
| `agent-backend/agent.py` | Bounded model–tool–observation loop |
| `agent-backend/llm_client.py` | DeepSeek, demo, and fake runtimes |
| `agent-backend/tool_executor.py` | Validation, roles, confirmation, retry, audit |
| `agent-backend/main.py` | App factory and HTTP/SSE endpoints |
| `agent-frontend/` | Safe, status-aware dashboard |
| `tests/` | Unit, API, UI contract, scenario, package, and optional live tests |
| `report.md` | Architecture, evidence, limitations, sources, contribution table |

Before submission, complete every `FILL BEFORE SUBMISSION` field in `report.md` with real member names, IDs, contributions, and percentages.
