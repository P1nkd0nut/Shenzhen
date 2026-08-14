# Assignment 1 High-Score Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a real, safe, testable DeepSeek tool-calling sales agent while preserving the existing classroom dashboard.

**Architecture:** A bounded `ReActAgent` delegates model decisions to an injected runtime and all tool calls to one strict `ToolExecutor`. Storage, policy, business tools, API delivery, and UI rendering remain separate and independently testable.

**Tech Stack:** Python 3.11+, FastAPI, Pydantic v2, OpenAI Python SDK configured for DeepSeek, pytest, HTTPX, React 18 browser build, Server-Sent Events.

## Global Constraints

- Work only on `feature/assignment1-high-score`; never commit directly to `main`.
- Write and run a failing test before each production behavior change.
- Real DeepSeek calls are opt-in; automated tests use `FakeLLM`.
- Never commit `.env`, API keys, customer emails in logs, caches, or generated traces.
- Keep the existing HTTP routes compatible where practical.
- Display concise decision summaries, never hidden chain-of-thought.
- Emit explicit final status: `completed`, `failed`, `blocked`, `incomplete`, or `confirmation_required`.

---

### Task 1: Reproducible project and test harness

**Files:**
- Create: `Theory 1/requirements.txt`
- Create: `Theory 1/.env.example`
- Create: `Theory 1/pytest.ini`
- Create: `Theory 1/tests/conftest.py`
- Create: `Theory 1/tests/test_baseline_contract.py`
- Create: `Theory 1/README.md`

**Interfaces:**
- Consumes: current `agent-backend` package and frontend files.
- Produces: repeatable dependency installation, package import helper, and one-command test entrypoint.

- [x] Write a failing test that imports `agent-backend.main` and calls `/api/health` with `TestClient`.
- [x] Run `pytest -q Theory\ 1/tests/test_baseline_contract.py` and verify it fails because FastAPI/app dependencies are unavailable or the app is not injectable.
- [x] Add pinned dependencies and a test fixture that places `Theory 1` on `sys.path`.
- [x] Add minimal README setup, `.env.example`, and test commands.
- [x] Install dependencies and rerun the baseline test until it passes.
- [x] Commit with `build: add reproducible test harness`.

### Task 2: Strict models and correct quote rules

**Files:**
- Create: `Theory 1/agent-backend/models.py`
- Modify: `Theory 1/agent-backend/tools.py`
- Create: `Theory 1/tests/test_quote_rules.py`

**Interfaces:**
- Produces: `QuoteItem`, `CalculateQuoteInput`, `ToolResult`, `AgentStatus`, and `calculate_quote(...)` using validated inputs and `Decimal`.

- [x] Write failing tests for quantity 10/20, negative quantity, empty items, unknown customer/product/promo, insufficient stock, exact money, and seven-day validity.
- [x] Run the focused tests and confirm each fails for the current behavior.
- [x] Implement strict Pydantic models with `ConfigDict(extra="forbid")`, positive quantities, and non-empty item lists.
- [x] Update `calculate_quote` to validate IDs/stock/promo, use `Decimal`, and compute validity from an injected/current date.
- [x] Run quote tests and the baseline suite.
- [x] Commit with `fix: enforce reliable quote rules`.

### Task 3: Unified tool executor and error contract

**Files:**
- Create: `Theory 1/agent-backend/tool_executor.py`
- Modify: `Theory 1/agent-backend/tools.py`
- Create: `Theory 1/tests/test_tool_executor.py`

**Interfaces:**
- Produces: `ToolDefinition`, `ToolExecutor.execute(name, arguments, context) -> ToolResult`, `ExecutionContext(session_id, role, confirmed)`.

- [x] Write failing tests for unknown tools, extra arguments, validation errors, business errors, permission errors, and normalized result fields.
- [x] Verify failures against the current direct registry calls.
- [x] Register each tool with its callable, input model, role, retry policy, and side-effect flag.
- [x] Validate every call with `model_validate`, map exceptions to stable error codes, and return one `ToolResult` shape.
- [x] Run executor and quote suites.
- [x] Commit with `feat: add validated tool executor`.

### Task 4: Session-scoped storage, retry, tickets, and audit

**Files:**
- Create: `Theory 1/agent-backend/storage.py`
- Modify: `Theory 1/agent-backend/tools.py`
- Modify: `Theory 1/agent-backend/tool_executor.py`
- Create: `Theory 1/tests/test_storage_and_retries.py`

**Interfaces:**
- Produces: `SessionStore`, `MemoryStore`, `TicketStore`, `AuditStore`, `FailureInjector`, and one-retry transient policy.

- [x] Write failing tests proving two sessions do not share chat/failure state, memory writes are atomic, a transient timeout retries once, persistent timeout stops, and ticket creation requires confirmation.
- [x] Run the focused suite and confirm the existing global state fails isolation/retry expectations.
- [x] Implement locked stores with injectable paths, per-session failures, redacted audit events, and deterministic ticket IDs.
- [x] Add `create_support_ticket` and connect retry/audit behavior through `ToolExecutor`.
- [x] Run focused and full tests.
- [x] Commit with `feat: isolate sessions and add reliable recovery`.

### Task 5: DeepSeek runtime and bounded agent loop

**Files:**
- Create: `Theory 1/agent-backend/llm_client.py`
- Replace: `Theory 1/agent-backend/agent.py`
- Create: `Theory 1/tests/test_agent_loop.py`

**Interfaces:**
- Produces: `ModelTurn`, `ToolCall`, `LLMClient` protocol, `DeepSeekClient`, `DemoLLM`, `FakeLLM`, and `ReActAgent.run_step_by_step(...)`.

- [x] Write failing FakeLLM tests for two-tool success, observation-driven next action, clarification, confirmation, policy block, model error, max iterations, and max tool calls.
- [x] Verify current regex agent fails model-decision and explicit-status tests.
- [x] Implement OpenAI-compatible DeepSeek client using `DEEPSEEK_API_KEY`, `DEEPSEEK_MODEL` (default `deepseek-v4-flash`), and `https://api.deepseek.com`.
- [x] Implement the bounded loop, structured observations, concise decision events, and explicit final statuses.
- [x] Keep `DemoLLM` deterministic and label the active mode; never silently fall back.
- [x] Run agent, executor, storage, and quote suites.
- [x] Commit with `feat: implement real model tool loop`.

### Task 6: App factory, secure API, trace export, and health

**Files:**
- Replace: `Theory 1/agent-backend/main.py`
- Create: `Theory 1/tests/test_api.py`

**Interfaces:**
- Produces: `create_app(settings=None, runtime=None, stores=None)`, typed `/api/chat`, `/api/run-tool`, `/api/trace/{request_id}`, `/api/health`, and scoped chaos endpoints.

- [x] Write failing TestClient tests for dependency injection, session IDs, HTTP error codes, SSE final status, mode health, trace redaction, and configured CORS.
- [x] Verify the singleton app and HTTP-200 error wrapper fail these contracts.
- [x] Implement the app factory, request/session IDs, typed errors, same-origin/default CORS, and redacted trace export.
- [x] Keep legacy route names so the current frontend continues to load.
- [x] Run API and full backend tests.
- [x] Commit with `feat: expose secure observable agent API`.

### Task 7: Safe and status-aware frontend

**Files:**
- Modify: `Theory 1/agent-frontend/index.html`
- Modify: `Theory 1/agent-frontend/style.css`
- Create: `Theory 1/tests/test_frontend_contract.py`

**Interfaces:**
- Consumes: typed SSE events from Task 6.
- Produces: safe text rendering, status badges, runtime badge, request metrics, trace download, and preset demo buttons.

- [x] Write failing source-contract tests that reject `dangerouslySetInnerHTML`, require all final statuses, and require mode/request/trace controls.
- [x] Confirm the current page fails the source-contract tests.
- [x] Replace raw HTML insertion with React text nodes and `white-space: pre-wrap`; add status-aware cards and badges.
- [x] Add success, transient failure, persistent failure, security, and clarification presets plus trace download.
- [x] Run frontend contract and full tests.
- [x] Commit with `fix: secure and clarify agent dashboard`.

### Task 8: Demo suite and continuous integration

**Files:**
- Create: `Theory 1/tests/test_demo_scenarios.py`
- Create: `.github/workflows/assignment1-tests.yml`
- Create: `Theory 1/Run Tests.cmd`
- Create: `Theory 1/Start.cmd`

**Interfaces:**
- Produces: machine-verifiable success, retry, failure, security, and clarification demonstrations.

- [x] Write scenario tests asserting required tool calls and final status for all five demos.
- [x] Verify at least the new ticket/security scenarios fail before completing their fixtures.
- [x] Add deterministic demo fixtures and scripts; configure Actions for Python 3.11 and `pytest -q`.
- [x] Run each core demo five times and record only observed pass counts.
- [x] Run the complete suite.
- [x] Commit with `test: add automated agent demonstrations`.

### Task 9: Accurate report and clean submission package

**Files:**
- Replace: `Theory 1/report.md`
- Modify: `Theory 1/README.md`
- Modify: `.gitignore`
- Create: `Theory 1/package_submission.py`
- Create: `Theory 1/tests/test_submission_contract.py`

**Interfaces:**
- Produces: accurate report, contribution placeholders clearly marked for human completion, source citations, and an allowlisted ZIP builder.

- [x] Write failing contract tests for local `file:///` links, inaccurate tool counts, secret/cache/PPT inclusion, and required documentation sections.
- [x] Confirm the current report/package state fails.
- [x] Rewrite the report to match the implemented architecture and real test evidence; cite ReAct, DeepSeek tool calls, Pydantic, FastAPI testing, OWASP, and AgentDojo.
- [x] Implement an allowlisted packager that excludes `.env`, keys, logs, caches, lecture slides, and extracted text.
- [x] Run submission and full test suites; build and inspect one ZIP.
- [x] Commit with `docs: finalize reproducible assignment submission`.

### Task 10: Final verification and publication

**Files:**
- No production files expected; update plan checkboxes and report evidence only with observed values.

**Interfaces:**
- Produces: verified local feature branch and a publication-ready change set. Remote publication is deferred because the user requested no remote repository changes yet.

- [x] Run `python -m compileall -q "Theory 1/agent-backend"`.
- [x] Run `pytest -q` from `Theory 1` and record exact pass/skip counts.
- [x] Run package inspection and secret scan.
- [x] Review `git diff --check`, `git status -sb`, and the full branch diff.
- [ ] Push `feature/assignment1-high-score` only after the user explicitly authorizes remote changes.
- [ ] Open a draft PR only after the user explicitly authorizes remote changes.
