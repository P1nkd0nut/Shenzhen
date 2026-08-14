# Branch Report: `agent/shenzhen-user-contribution`

**Repository:** `P1nkd0nut/Shenzhen`

**Branch:** `agent/shenzhen-user-contribution`

**Report language:** English

**Report date:** 2026-08-14

## 1. Executive summary

This branch contains a reliable ReAct-style sales and customer-service agent.
The application accepts a natural-language request, lets a runtime decide
whether tools are required, validates every tool call centrally, executes the
operation with retries and policy checks, and streams the decision/action/
observation/final-answer trace to a browser dashboard.

The branch supports two practical runtime modes:

- `demo`: deterministic, offline, repeatable behavior for classroom use.
- `llm`: real DeepSeek-compatible function calling with request-scoped API-key
  support.

The final user-visible labels are intentionally limited to three values:
`Completed`, `Failed`, and `Blocked`. In LLM mode, the model selects the label
using a final `STATUS:` line. In demo mode, missing required input is reported
as `Failed` instead of being mistaken for a completed request.

## 2. Current functionality

### Agent loop

`agent-backend/agent.py` implements a bounded model-tool-observation loop.
It provides:

- maximum iteration and tool-call limits;
- explicit final status events over Server-Sent Events (SSE);
- preservation of unresolved validation and business errors;
- safe termination for model failures, timeouts, permission failures, and
  confirmation-required side effects;
- session history and request IDs for traceability; and
- redaction before content is stored, streamed, or exported.

### Runtime clients

`agent-backend/llm_client.py` provides three runtime implementations:

- `DemoLLM` for deterministic offline demonstrations;
- `DeepSeekClient` for OpenAI-compatible DeepSeek tool calling; and
- `FakeLLM` for isolated automated tests.

The DeepSeek client parses the model-selected final status and removes the
protocol line from the text shown to the user. A missing or invalid model label
cannot silently become `Completed`.

### Registered business tools

| Tool | Purpose | Main safeguards |
|---|---|---|
| `query_inventory` | Check product stock and price. | Strict product-ID validation and retry handling. |
| `get_customer_history` | Read an authorized customer record. | Role checks and email redaction. |
| `calculate_quote` | Produce a validated quote. | Positive quantities, stock checks, valid discounts, decimal money. |
| `fetch_customer_memories` | Read saved customer preferences. | Authorized access and isolated persistent storage. |
| `remember_customer_fact` | Save a customer preference. | Explicit confirmation and atomic storage. |
| `create_support_ticket` | Create a support ticket. | Explicit confirmation and validated input. |

### Security and reliability controls

- Tool allowlisting prevents unregistered function execution.
- Pydantic models reject malformed and extra input fields.
- Role and permission checks run before business operations.
- Side effects require `confirmed=true`; the final user-visible status is
  `Blocked` while the internal diagnostic error code remains
  `confirmation_required`.
- Prompt-injection and credential-like input are blocked before model access.
- Customer emails, secrets, tool arguments, traces, and session history are
  redacted where appropriate.
- Transient timeouts are retried once; persistent failures become `Failed`.
- Session state, failure injection, audit records, and request traces are
  isolated by request/session identifiers.

### Browser dashboard and API

The React dashboard in `agent-frontend/` provides:

- chat and streaming ReAct trace visualization;
- runtime mode and service-health indicators;
- the three final status labels;
- request ID and trace download controls;
- deterministic demonstration presets;
- a validated single-tool workbench; and
- a page-local DeepSeek API-key panel that never persists the key.

The FastAPI application exposes health, tool-schema, chat-stream, direct-tool,
trace, and chaos/failure-control endpoints. See `agent-backend/main.py` for the
complete route surface.

## 3. Installation

### Requirements

- Windows, macOS, or Linux with Python 3.11 or newer.
- A modern browser for the dashboard.
- A DeepSeek API key only when `llm` mode or the optional live smoke test is
  required.

### Windows one-click setup

From the `Theory 1` directory:

1. Double-click `Run Tests.cmd`. It creates the local `.venv`, installs the
   pinned dependencies, and runs the deterministic test suite.
2. Double-click `Start.cmd` to start the web application.
3. Open <http://127.0.0.1:8000>.

Both scripts resolve their own directory, so the space in the folder name does
not require a special current working directory.

### Manual setup

```powershell
cd "Theory 1"
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

The default mode is `demo`, so the `.env` file can remain without a key for
offline use.

### DeepSeek LLM setup

Set the following values in a local `.env` file or in the process environment.
Do not commit the real API key:

```text
AGENT_MODE=llm
DEEPSEEK_API_KEY=your-local-key
DEEPSEEK_MODEL=deepseek-v4-flash
```

The dashboard can also send a key through the `X-DeepSeek-API-Key` request
header. That key is used only for that request-scoped LLM run and is cleared by
the page refresh or the dashboard's **Clear key** action.

## 4. Running and validation

### Run the deterministic suite

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The same operation is available by double-clicking `Run Tests.cmd`. The suite
covers the agent loop, API endpoints, tools, storage/retries, frontend
contracts, delivery scripts, submission packaging, and deterministic demo
scenarios.

### Start the dashboard

```powershell
.\.venv\Scripts\python.exe -m uvicorn agent-backend.main:app --host 127.0.0.1 --port 8000
```

Then open <http://127.0.0.1:8000>. `Start.cmd` runs the same command and loads
`AGENT_MODE` from the environment or `.env`, defaulting to `demo`.

### Optional paid smoke test

```powershell
$env:RUN_LIVE_TESTS="1"
$env:DEEPSEEK_API_KEY="your-local-key"
.\.venv\Scripts\python.exe -m pytest -q tests\test_live_deepseek.py
```

This test is skipped unless both environment variables are present. It checks
that DeepSeek selects the inventory tool, receives its observation, and emits a
completed result with the new status protocol.

### CI validation

`.github/workflows/assignment1-tests.yml` runs on Windows with Python 3.11,
installs `Theory 1/requirements.txt`, and executes `python -m pytest -q`.
The workflow does not require a model key because the default suite uses
`DemoLLM` and `FakeLLM`.

## 5. Comparison with `main`

The comparison is measured against the repository's `main` branch. The final
values below include the current bug fixes and this report, after the sync
commit is pushed:

- **Commit divergence:** 27 commits ahead, 0 commits behind.
- **Changed files:** 41 tracked files.
- **Change volume:** 6,871 insertions and 1,426 deletions in the final
  `git diff --stat main..HEAD`; the branch includes the full Assignment 1
  implementation plus the current status-label and offline-clarification
  fixes.

Functionally, the branch adds the following capabilities beyond the baseline
`main` implementation:

1. A modular, bounded ReAct agent loop instead of a fixed demonstration flow.
2. DeepSeek-compatible function calling with a deterministic offline fallback.
3. Six validated business tools with role, confirmation, retry, and audit
   controls.
4. A FastAPI backend with SSE chat streaming, trace export, health checks, and
   failure-injection endpoints.
5. A status-aware React dashboard with request tracing and local key handling.
6. Session isolation, atomic memory persistence, redaction, and prompt-
   injection/credential-input gates.
7. A comprehensive pytest suite and Windows GitHub Actions validation.
8. Reproducible setup scripts, pinned dependencies, documentation, submission
   packaging, and design/implementation records.

The current branch also removes obsolete standalone backend test scripts in
favor of the structured `Theory 1/tests/` suite.

## 6. Important files

| File or directory | Role |
|---|---|
| `agent-backend/agent.py` | Bounded orchestration and final status policy. |
| `agent-backend/llm_client.py` | DeepSeek, demo, and fake runtimes. |
| `agent-backend/tool_executor.py` | Validation, permissions, confirmation, retry, and audit. |
| `agent-backend/main.py` | FastAPI app factory and HTTP/SSE endpoints. |
| `agent-frontend/index.html` | Dashboard UI and three-label rendering. |
| `agent-frontend/style.css` | Dashboard styling and status colors. |
| `tests/` | Automated unit, integration, contract, scenario, and optional live tests. |
| `README.md` | Setup, runtime modes, API routes, and usage guide. |
| `branch-report.md` | This branch-level functionality and synchronization report. |
| `package_submission.py` | Deterministic allowlisted ZIP builder. |

## 7. Known limitations

- Inventory, customer, memory, and ticket data are classroom mock data.
- The prompt-injection gate is a focused demonstrator, not a complete security
  classifier or sandbox.
- The browser uses CDN-hosted React and Babel assets.
- Real model output is nondeterministic, so CI intentionally uses deterministic
  runtimes; the live test is opt-in and may consume API credits.
- Team names, student IDs, contribution descriptions, and percentages remain
  intentionally marked for student completion in `report.md`.
