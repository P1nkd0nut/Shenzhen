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

- [ ] Write a failing test that imports `agent-backend.main` and calls `/api/health` with `TestClient`.
- [ ] Run `pytest -q Theory\ 1/tests/test_baseline_contract.py` and verify it fails because FastAPI/app dependencies are unavailable or the app is not injectable.
- [ ] Add pinned dependencies and a test fixture that places `Theory 1` on `sys.path`.
- [ ] Add minimal README setup, `.env.example`, and test commands.
- [ ] Install dependencies and rerun the baseline test until it passes.
- [ ] Commit with `build: add reproducible test harness`.

### Task 2: Strict models and correct quote rules

**Files:**
- Create: `Theory 1/agent-backend/models.py`
- Modify: `Theory 1/agent-backend/tools.py`
- Create: `Theory 1/tests/test_quote_rules.py`

**Interfaces:**
- Produces: `QuoteItem`, `CalculateQuoteInput`, `ToolResult`, `AgentStatus`, and `calculate_quote(...)` using validated inputs and `Decimal`.

- [ ] Write failing tests for quantity 10/20, negative quantity, empty items, unknown customer/product/promo, insufficient stock, exact money, and seven-day validity.
- [ ] Run the focused tests and confirm each fails for the current behavior.
- [ ] Implement strict Pydantic models with `ConfigDict(extra="forbid")`, positive quantities, and non-empty item lists.
- [ ] Update `calculate_quote` to validate IDs/stock/promo, use `Decimal`, and compute validity from an injected/current date.
- [ ] Run quote tests and the baseline suite.
- [ ] Commit with `fix: enforce reliable quote rules`.

### Task 3: Unified tool executor and error contract

**Files:**
- Create: `Theory 1/agent-backend/tool_executor.py`
- Modify: `Theory 1/agent-backend/tools.py`
- Create: `Theory 1/tests/test_tool_executor.py`

**Interfaces:**
- Produces: `ToolDefinition`, `ToolExecutor.execute(name, arguments, context) -> ToolResult`, `ExecutionContext(session_id, role, confirmed)`.

- [ ] Write failing tests for unknown tools, extra arguments, validation errors, business errors, permission errors, and normalized result fields.
- [ ] Verify failures against the current direct registry calls.
- [ ] Register each tool with its callable, input model, role, retry policy, and side-effect flag.
- [ ] Validate every call with `model_validate`, map exceptions to stable error codes, and return one `ToolResult` shape.
- [ ] Run executor and quote suites.
- [ ] Commit with `feat: add validated tool executor`.

### Task 4: Session-scoped storage, retry, tickets, and audit

**Files:**
- Create: `Theory 1/agent-backend/storage.py`
- Modify: `Theory 1/agent-backend/tools.py`
- Modify: `Theory 1/agent-backend/tool_executor.py`
- Create: `Theory 1/tests/test_storage_and_retries.py`

**Interfaces:**
- Produces: `SessionStore`, `MemoryStore`, `TicketStore`, `AuditStore`, `FailureInjector`, and one-retry transient policy.

- [ ] Write failing tests proving two sessions do not share chat/failure state, memory writes are atomic, a transient timeout retries once, persistent timeout stops, and ticket creation requires confirmation.
- [ ] Run the focused suite and confirm the existing global state fails isolation/retry expectations.
- [ ] Implement locked stores with injectable paths, per-session failures, redacted audit events, and deterministic ticket IDs.
- [ ] Add `create_support_ticket` and connect retry/audit behavior through `ToolExecutor`.
- [ ] Run focused and full tests.
- [ ] Commit with `feat: isolate sessions and add reliable recovery`.

### Task 5: DeepSeek runtime and bounded agent loop

**Files:**
- Create: `Theory 1/agent-backend/llm_client.py`
- Replace: `Theory 1/agent-backend/agent.py`
- Create: `Theory 1/tests/test_agent_loop.py`

**Interfaces:**
- Produces: `ModelTurn`, `ToolCall`, `LLMClient` protocol, `DeepSeekClient`, `DemoLLM`, `FakeLLM`, and `ReActAgent.run_step_by_step(...)`.

- [ ] Write failing FakeLLM tests for two-tool success, observation-driven next action, clarification, confirmation, policy block, model error, max iterations, and max tool calls.
- [ ] Verify current regex agent fails model-decision and explicit-status tests.
- [ ] Implement OpenAI-compatible DeepSeek client using `DEEPSEEK_API_KEY`, `DEEPSEEK_MODEL` (default `deepseek-v4-flash`), and `https://api.deepseek.com`.
- [ ] Implement the bounded loop, structured observations, concise decision events, and explicit final statuses.
- [ ] Keep `DemoLLM` deterministic and label the active mode; never silently fall back.
- [ ] Run agent, executor, storage, and quote suites.
- [ ] Commit with `feat: implement real model tool loop`.

### Task 6: App factory, secure API, trace export, and health

**Files:**
- Replace: `Theory 1/agent-backend/main.py`
- Create: `Theory 1/tests/test_api.py`

**Interfaces:**
- Produces: `create_app(settings=None, runtime=None, stores=None)`, typed `/api/chat`, `/api/run-tool`, `/api/trace/{request_id}`, `/api/health`, and scoped chaos endpoints.

- [ ] Write failing TestClient tests for dependency injection, session IDs, HTTP error codes, SSE final status, mode health, trace redaction, and configured CORS.
- [ ] Verify the singleton app and HTTP-200 error wrapper fail these contracts.
- [ ] Implement the app factory, request/session IDs, typed errors, same-origin/default CORS, and redacted trace export.
- [ ] Keep legacy route names so the current frontend continues to load.
- [ ] Run API and full backend tests.
- [ ] Commit with `feat: expose secure observable agent API`.

### Task 7: Safe and status-aware frontend

**Files:**
- Modify: `Theory 1/agent-frontend/index.html`
- Modify: `Theory 1/agent-frontend/style.css`
- Create: `Theory 1/tests/test_frontend_contract.py`

**Interfaces:**
- Consumes: typed SSE events from Task 6.
- Produces: safe text rendering, status badges, runtime badge, request metrics, trace download, and preset demo buttons.

- [ ] Write failing source-contract tests that reject `dangerouslySetInnerHTML`, require all final statuses, and require mode/request/trace controls.
- [ ] Confirm the current page fails the source-contract tests.
- [ ] Replace raw HTML insertion with React text nodes and `white-space: pre-wrap`; add status-aware cards and badges.
- [ ] Add success, transient failure, persistent failure, security, and clarification presets plus trace download.
- [ ] Run frontend contract and full tests.
- [ ] Commit with `fix: secure and clarify agent dashboard`.

### Task 8: Demo suite and continuous integration

**Files:**
- Create: `Theory 1/tests/test_demo_scenarios.py`
- Create: `.github/workflows/assignment1-tests.yml`
- Create: `Theory 1/Run Tests.cmd`
- Create: `Theory 1/Start.cmd`

**Interfaces:**
- Produces: machine-verifiable success, retry, failure, security, and clarification demonstrations.

- [ ] Write scenario tests asserting required tool calls and final status for all five demos.
- [ ] Verify at least the new ticket/security scenarios fail before completing their fixtures.
- [ ] Add deterministic demo fixtures and scripts; configure Actions for Python 3.11 and `pytest -q`.
- [ ] Run each core demo five times and record only observed pass counts.
- [ ] Run the complete suite.
- [ ] Commit with `test: add automated agent demonstrations`.

### Task 9: Accurate report and clean submission package

**Files:**
- Replace: `Theory 1/report.md`
- Modify: `Theory 1/README.md`
- Modify: `.gitignore`
- Create: `Theory 1/package_submission.py`
- Create: `Theory 1/tests/test_submission_contract.py`

**Interfaces:**
- Produces: accurate report, contribution placeholders clearly marked for human completion, source citations, and an allowlisted ZIP builder.

- [ ] Write failing contract tests for local `file:///` links, inaccurate tool counts, secret/cache/PPT inclusion, and required documentation sections.
- [ ] Confirm the current report/package state fails.
- [ ] Rewrite the report to match the implemented architecture and real test evidence; cite ReAct, DeepSeek tool calls, Pydantic, FastAPI testing, OWASP, and AgentDojo.
- [ ] Implement an allowlisted packager that excludes `.env`, keys, logs, caches, lecture slides, and extracted text.
- [ ] Run submission and full test suites; build and inspect one ZIP.
- [ ] Commit with `docs: finalize reproducible assignment submission`.

### Task 10: Final verification and publication

**Files:**
- No production files expected; update plan checkboxes and report evidence only with observed values.

**Interfaces:**
- Produces: verified feature branch and draft pull request to `P1nkd0nut/Shenzhen:main`.

- [ ] Run `python -m compileall -q "Theory 1/agent-backend"`.
- [ ] Run `pytest -q` from `Theory 1` and record exact pass/skip counts.
- [ ] Run package inspection and secret scan.
- [ ] Review `git diff --check`, `git status -sb`, and the full branch diff.
- [ ] Push `feature/assignment1-high-score` after GitHub write authentication is available.
- [ ] Open a draft PR describing changes, root causes, user impact, and verification evidence.
