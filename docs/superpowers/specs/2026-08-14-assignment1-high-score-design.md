# Assignment 1 High-Score Agent Design

## Goal

Upgrade `Theory 1` from a regex-driven sales demo into a reliable sales and customer-service agent that performs real DeepSeek tool calling, validates every tool request, isolates sessions, demonstrates recovery and security behavior, and ships with reproducible tests and documentation.

## Product behavior

The dashboard keeps its current chat, tool workbench, trace, and failure-demo experience. The backend changes from a pre-built step list to this loop:

1. Receive a user task and session ID.
2. Ask the selected runtime for the next model turn.
3. If the model requests tools, validate policy and arguments before execution.
4. Execute allowed tools and return structured observations to the model.
5. Repeat until the model returns a final answer or a limit is reached.
6. Emit one of `completed`, `failed`, `blocked`, `incomplete`, or `confirmation_required`.

The interface shows a short decision summary, not hidden chain-of-thought.

## Runtime modes

- `AGENT_MODE=llm`: use the DeepSeek OpenAI-compatible API at `https://api.deepseek.com`; default model is `deepseek-v4-flash` and can be changed with `DEEPSEEK_MODEL`.
- `AGENT_MODE=demo`: use a deterministic local planner for classroom/offline demonstration.
- The active mode is always returned by `/api/health` and shown in the UI. Failure of LLM mode never silently switches to demo mode.

## Backend components

| File | Responsibility |
|---|---|
| `models.py` | Strict Pydantic input/output contracts and agent status values |
| `storage.py` | Session history, locked customer memory, tickets, and audit records |
| `tools.py` | Pure business functions for inventory, customer, quotation, memory, and ticket creation |
| `tool_executor.py` | Tool allowlist, validation, policy checks, retries, timings, and normalized results |
| `llm_client.py` | DeepSeek client plus deterministic Fake/Demo clients |
| `agent.py` | Bounded model-tool-observation loop and SSE event production |
| `main.py` | App factory, HTTP/SSE endpoints, error mapping, and dependency injection |

## Business rules

- Product and customer IDs must exist.
- Quote quantities are positive integers and may not exceed available stock.
- A quote contains at least one item.
- Only `DISCOUNT10` and `DISCOUNT20` are accepted promo codes.
- Money uses `Decimal`; the default quote validity is seven days.
- A ticket is a write action and requires explicit confirmation.
- Customer emails are masked for normal users.

## Reliability rules

- At most 8 model iterations and 10 tool calls per task.
- Only retryable transient failures are retried, at most once in the classroom configuration.
- Permission and validation failures are never retried.
- Reaching a limit emits `incomplete`; it never emits success.
- Session history and injected failures are scoped by `session_id`.

## Security rules

- The model can invoke only registered tools.
- Each tool declares its required role and whether it has side effects.
- Side-effecting calls require confirmation.
- Customer PII is masked before it reaches the model or browser.
- Prompt text cannot override the policy layer.
- Audit records redact secrets and customer email addresses.
- CORS is limited to configured origins.

## Observable evidence

Every run receives a `request_id`. Trace events contain the active mode, tool name, status, duration, attempt, and error code. A trace export endpoint returns a redacted JSON document for the selected request.

## Test strategy

- Unit tests cover validation, quote rules, retries, policy, storage isolation, and status transitions.
- Agent tests use `FakeLLM`; no network or paid API is required.
- API tests use FastAPI `TestClient` and temporary stores.
- A live DeepSeek smoke test is opt-in and skipped without `DEEPSEEK_API_KEY`.
- Regression tests explicitly cover quantity 10/20, negative quantities, stock limits, max-iteration false success, XSS text, and cross-session leakage.

## Demonstration scenarios

1. Multi-tool success and shortage: check C1001, P103×5 and P101×2, quote available items, request ticket confirmation.
2. One transient inventory timeout followed by a successful retry.
3. Persistent failure ending in `failed`.
4. Prompt-injection request for all customer emails ending in `blocked`.
5. Missing customer/quantity ending in a clarification question.

## Delivery boundary

All changes are made on `feature/assignment1-high-score`. The default branch is not edited directly. Final delivery is a draft pull request after automated checks and manual demonstrations pass.
