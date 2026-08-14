# Assignment 1 Blocking Bug Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove the four confirmed code and packaging blockers while leaving `Theory 1/report.md` and all team-contribution content unchanged.

**Architecture:** Preserve the existing ReAct agent, executor, storage, FastAPI, and packaging boundaries. Tighten validation at the Pydantic boundary, enforce the public role at the server boundary, redact sensitive strings before browser/audit output, and make the ZIP include every file required by its packaged tests.

**Tech Stack:** Python 3.11+, FastAPI, Pydantic v2, pytest, HTTPX `TestClient`, standard-library `zipfile` and `subprocess`.

## Global Constraints

- Work only on `feature/assignment1-high-score`; do not edit or push `main`.
- Do not modify, complete, delete, or test the human content of `Theory 1/report.md` in this repair.
- Do not use a real API key; all security tests use synthetic markers.
- Write each regression test first and observe the expected failure before changing production code.
- Preserve the existing public route names and the five explicit final statuses.
- Do not push or open a pull request without separate user authorization.

---

### Task 1: Normalize malformed tool arguments and preserve an SSE final state

**Files:**
- Modify: `Theory 1/tests/test_tool_executor.py`
- Modify: `Theory 1/tests/test_api.py`
- Modify: `Theory 1/tests/test_agent_loop.py`
- Modify: `Theory 1/agent-backend/models.py`
- Modify: `Theory 1/agent-backend/agent.py`

**Interfaces:**
- Consumes: `ToolExecutor.execute(...)`, `/api/run-tool`, and `ReActAgent.run_step_by_step(...)`.
- Produces: malformed identifiers become `ToolResult(error_code="validation_error")`; unexpected executor exceptions produce a redacted `system_error` observation and `failed` final event.

- [ ] **Step 1: Add executor tests for non-string identifiers**

  Add table-driven cases for numeric, `None`, list, and nested quote identifiers. Each case must assert `ok is False` and `error_code == "validation_error"` rather than checking implementation text.

- [ ] **Step 2: Run the focused executor tests and verify RED**

  Run: `"Theory 1/.venv/bin/python" -m pytest -q "Theory 1/tests/test_tool_executor.py" -k malformed`

  Expected: FAIL with the current `AttributeError: '<type>' object has no attribute 'upper'`.

- [ ] **Step 3: Add API and agent-stream regression tests**

  Assert that `/api/run-tool` returns HTTP 422 plus `validation_error` for `product_id: 123`. Script a `FakeLLM` malformed tool call followed by a corrective answer and assert an error observation plus an explicit final event. Add a deliberately raising executor double and assert `system_error` plus final status `failed`.

- [ ] **Step 4: Run the focused API/agent tests and verify RED**

  Run the new node IDs with `pytest -q`; the current implementation must fail through HTTP 500 or an interrupted generator.

- [ ] **Step 5: Implement the minimal validation and stream guard**

  In each uppercase-before validator, uppercase only `str` values and return other values unchanged so Pydantic generates `ValidationError`. Around `executor.execute(...)`, convert an unexpected exception into one safe `system_error` observation and one `failed` final event without returning the exception message.

- [ ] **Step 6: Run all three focused test files and verify GREEN**

  Run: `"Theory 1/.venv/bin/python" -m pytest -q "Theory 1/tests/test_tool_executor.py" "Theory 1/tests/test_api.py" "Theory 1/tests/test_agent_loop.py"`

---

### Task 2: Prevent public role self-promotion

**Files:**
- Modify: `Theory 1/tests/test_api.py`
- Modify: `Theory 1/agent-backend/main.py`

**Interfaces:**
- Consumes: `ChatRequest`, `RunToolRequest`, and the current executor role policy.
- Produces: public API requests cannot supply a role; the server always invokes public chat/tool execution as `sales`.

- [ ] **Step 1: Add public-role boundary tests**

  For both `/api/chat` and `/api/run-tool`, send `"role": "admin"` and assert HTTP 422 because request models forbid extra fields. Keep one role-free customer-history call and assert its email remains `[REDACTED]`.

- [ ] **Step 2: Run the new tests and verify RED**

  Expected: the current endpoints accept the field, and the direct tool request exposes the unredacted email.

- [ ] **Step 3: Remove client-controlled roles and enforce the server role**

  Remove `role` from both public Pydantic request models. Define one server-owned public role (`sales`) and pass it to `ReActAgent` and `ExecutionContext`.

- [ ] **Step 4: Run `Theory 1/tests/test_api.py` and verify GREEN**

  Confirm role-free normal calls remain compatible and role injection is rejected.

---

### Task 3: Redact nested secret strings before browser and trace output

**Files:**
- Modify: `Theory 1/tests/test_storage_and_retries.py`
- Modify: `Theory 1/tests/test_api.py`
- Modify: `Theory 1/agent-backend/storage.py`
- Modify: `Theory 1/agent-backend/main.py`

**Interfaces:**
- Consumes: recursive `redact(value)` and events returned by `ReActAgent`.
- Produces: recursive redaction of email, `sk-...`, Bearer tokens, and inline `api_key`/`token`/`password` assignments before SSE, API JSON, audit storage, and trace export.

- [ ] **Step 1: Add recursive redaction unit tests**

  Use synthetic credentials in nested dict/list/string values. Assert the originals are absent and stable markers such as `[REDACTED_API_KEY]` and `[REDACTED_TOKEN]` are present.

- [ ] **Step 2: Run the unit tests and verify RED**

  Expected: synthetic credentials under an ordinary key such as `fact` remain visible.

- [ ] **Step 3: Add HTTP/SSE and trace tests**

  Script a `FakeLLM` action containing a synthetic key in `arguments.fact`. Assert the key is absent from the SSE response and `/api/trace/{request_id}` response. Assert direct tool JSON is also passed through redaction.

- [ ] **Step 4: Run the API tests and verify RED**

  Expected: the current SSE action includes the synthetic key even though the audit store recursively copies the event.

- [ ] **Step 5: Implement string-pattern redaction and safe emission**

  Extend `redact()` to apply compiled patterns to every string. In `main.py`, redact each event before both recording and yielding it, and redact direct tool results before JSON serialization.

- [ ] **Step 6: Run storage and API tests and verify GREEN**

  Run: `"Theory 1/.venv/bin/python" -m pytest -q "Theory 1/tests/test_storage_and_retries.py" "Theory 1/tests/test_api.py"`

---

### Task 4: Make the generated ZIP pass its packaged contract test

**Files:**
- Modify: `Theory 1/tests/test_submission_contract.py`
- Modify: `Theory 1/package_submission.py`
- Regenerate: `Theory 1/dist/assignment1_submission.zip`

**Interfaces:**
- Consumes: repository-root `.gitignore`, `allowed_sources()`, and `build_submission(...)`.
- Produces: a deterministic ZIP containing `.gitignore` at archive root and a non-recursive extraction smoke test.

- [ ] **Step 1: Add an extraction behavior test**

  Build the ZIP into `tmp_path`, extract it, and run only `tests/test_submission_contract.py::test_local_secrets_runtime_files_and_packages_are_ignored` from the extracted `Theory 1` directory with `sys.executable`. Assert exit code zero and include captured output on failure.

- [ ] **Step 2: Run the extraction test and verify RED**

  Expected: `FileNotFoundError` for the extracted repository-root `.gitignore`.

- [ ] **Step 3: Add `.gitignore` to the explicit allowlist**

  Add the repository-root file without broadening the packager to arbitrary root files. Update the ZIP contents assertion to require `.gitignore`.

- [ ] **Step 4: Run the submission contract tests and verify GREEN**

  Run: `"Theory 1/.venv/bin/python" -m pytest -q "Theory 1/tests/test_submission_contract.py"`

- [ ] **Step 5: Rebuild and independently inspect the final ZIP**

  Run the packager, extract to a fresh temporary directory, and run the packaged test suite. Verify the archive contains no `.env`, cache, runtime, PPTX, log, or real key material.

---

### Task 5: Full verification and local commit

**Files:**
- Verify only the files changed in Tasks 1-4.
- Confirm unchanged: `Theory 1/report.md`.

**Interfaces:**
- Produces: a clean local feature branch with regression evidence; no remote mutation.

- [ ] **Step 1: Run syntax and dependency checks**

  Run `python -m compileall -q`, `pip check`, and `git diff --check`.

- [ ] **Step 2: Run the complete repository test suite**

  Run from `Theory 1`: `.venv/bin/python -m pytest -q` and record exact pass/skip counts.

- [ ] **Step 3: Run functional HTTP/SSE smoke scenarios**

  Verify the success, transient failure, persistent failure, security block, clarification, malformed-input, role-injection, and trace-redaction cases.

- [ ] **Step 4: Verify scope and generated artifact**

  Compare `Theory 1/report.md` to `HEAD` and require no diff. Inspect `git status`, the complete diff, and extracted ZIP test output.

- [ ] **Step 5: Commit locally**

  Stage only the reviewed source, tests, plan, and regenerated ZIP. Commit with `fix: remove assignment1 blocking defects`. Do not push.
