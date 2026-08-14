# Assignment 1 Reliability and Ephemeral API Key Design

## Goal

Bring `feature/assignment1-high-score` to an acceptable submission state by
fixing the four confirmed blockers while adding a user-facing DeepSeek API key
control that never persists the key on the server or in the browser.

## Scope

This change covers:

1. A browser-visible DeepSeek API key input, activation control, status, and
   clear control.
2. Request-scoped use of a browser-supplied API key.
3. DeepSeek V4 non-thinking tool-call compatibility.
4. Correct final status when tool errors remain unresolved.
5. Rejection of credentials before customer-memory persistence.
6. Correct `.env` precedence when starting on Windows.
7. Regression, packaging, and live-test coverage for these behaviors.

`Theory 1/report.md` and member-contribution content are explicitly out of
scope.

## Chosen API Key Design

The API key is held only in React state in the current browser page. It is not
written to `localStorage`, `sessionStorage`, cookies, `.env`, runtime files,
audit records, traces, or source files.

The key control contains:

- a password input with autocomplete disabled;
- an **Enable for this page** button;
- a visible configured/not-configured status that never reveals any key
  characters;
- a **Clear key** button;
- a short explanation that page refresh clears the key.

Activation moves the entered value into in-memory React state and clears the
visible input. Clearing removes both the draft and active values. Reloading the
page naturally discards both values.

For a chat request, the browser sends the active value in the
`X-DeepSeek-API-Key` request header. The backend constructs a request-scoped
`DeepSeekClient` and `ReActAgent`, reusing only the existing executor and
session stores. The key is not assigned to `app.state`, a module global, an
environment variable, or a persistent store. When streaming finishes, the
request-scoped objects become unreachable.

When the header is absent, the application continues to use the configured
default runtime. This preserves deterministic demo mode and the existing
environment-based LLM mode.

## Backend Interfaces

### Chat API

`POST /api/chat` accepts the optional `X-DeepSeek-API-Key` header.

- Header absent: use the application runtime configured at startup.
- Header present and nonblank: build a request-scoped `DeepSeekClient`.
- Header present but blank: treat it as absent.
- Never include the header value in validation errors, exceptions, SSE events,
  traces, audit records, or response bodies.

CORS configuration allows `X-DeepSeek-API-Key` for the documented local
origins.

### Runtime status

The existing health endpoint continues to report the default server runtime.
The frontend separately reports whether a page-local key is active. It must not
claim the key is valid before a real model request succeeds.

## DeepSeek V4 Compatibility

The current agent does not need model chain-of-thought to satisfy the
assignment. Every DeepSeek chat-completion request therefore explicitly sends:

```python
extra_body={"thinking": {"type": "disabled"}}
```

The ordinary `tool_choice="auto"` flow remains in use. This avoids the V4
thinking-mode requirements to remove `tool_choice` and replay
`reasoning_content`, while keeping native function calling and the visible
Decision → Action → Observation trace.

A protocol test must assert that thinking is explicitly disabled and that no
hidden chain-of-thought is surfaced in the UI or trace.

## Windows Startup Configuration

`Start.cmd` must not set `AGENT_MODE` before Python loads `.env`.
`AppSettings.from_env()` remains responsible for the `demo` default when no
configuration exists. This preserves environment-variable precedence and makes
the documented `.env` LLM configuration work.

The startup message must avoid claiming a mode that has not yet been loaded by
Python.

## Final-Status Semantics

The Agent tracks unresolved nonterminal tool errors by operation identity. An
operation identity contains the tool name and canonicalized arguments, so a
success for one product cannot erase a failure for another product.

- A later success for the same operation resolves that operation's earlier
  error.
- `timeout`, `system_error`, `permission_denied`, and
  `confirmation_required` retain their current immediate terminal behavior.
- If the model returns a final answer while a `business_error` or
  `validation_error` remains unresolved, the final status is `incomplete`, not
  `completed`.
- The final content includes a concise list of every unresolved tool error, so
  a successful last tool call cannot hide an earlier failure.
- If all previously failed operations are successfully corrected, the final
  status may be `completed`.

The operation-key implementation must remain generic, with stable JSON
canonicalization, while normalizing known identifier fields so equivalent
values such as `101` and `P101` can represent the same inventory target.

## Credential Persistence Protection

Sensitive credentials are rejected at the persistence boundary, not merely
redacted at the response boundary.

`MemoryStore.remember()` must refuse values matching supported credential
patterns, including:

- `sk-...` API keys;
- bearer tokens;
- inline `api_key`, `token`, or `password` assignments.

The error message is generic and never repeats the rejected value. The tool
executor returns a normalized non-success result. Direct tool calls and Agent
calls follow the same rule.

As defense in depth, session history stores redacted user and assistant text,
and model failure text is redacted before it reaches history, SSE, or audit.
The browser-supplied DeepSeek header is never part of session messages.

## Frontend Behavior

The key panel is visible near the runtime status and works on desktop and
mobile layouts. It must meet these functional requirements:

1. The input uses `type="password"` and an accessible label.
2. The key cannot be activated when the trimmed value is empty.
3. Activating a key clears the visible draft field.
4. Chat requests include the header only while a page-local key is active.
5. Clearing removes the header from all subsequent requests.
6. No persistence API is used anywhere in the frontend.
7. The status says only configured/not configured; it never displays a prefix,
   suffix, or masked key fragment.

## Error Handling

- An invalid or rejected DeepSeek key produces the existing visible `failed`
  final status through the model-request error path.
- Network and model errors must not echo request headers or credentials.
- A credential-like customer-memory fact produces a normalized tool error and
  no file change.
- Mixed-success tool requests produce `incomplete` with both successful output
  and explicit unresolved failures.

## Test Strategy

Implementation follows red-green-refactor test-driven development.

### Unit and API tests

- DeepSeek requests explicitly disable thinking.
- A supplied API-key header creates a request-scoped LLM runtime.
- The header value is absent from SSE, trace, audit, app state, and session
  history.
- Missing header preserves demo behavior.
- Browser source contains the password input, activation and clear controls,
  conditional header use, and no web-storage calls.
- `.env` LLM mode is not overridden by the Windows launcher.
- An unresolved quote or inventory failure ends as `incomplete`.
- Mixed success cannot hide an earlier failure.
- A later successful retry of the same operation can end as `completed`.
- Credential-like memory facts are rejected and never reach disk.

### End-to-end and delivery checks

- Run the complete deterministic suite.
- Run the opt-in DeepSeek live tool-call smoke test when a user supplies a key
  through the environment for test execution; no key is embedded in commands,
  source, or output.
- Start the local app and verify demo mode plus the request-scoped-key path.
- Build the deterministic submission ZIP, scan it for credential patterns,
  extract it, and run its complete test suite.
- Scan tracked files, ignored runtime files, and the generated archive for
  credential patterns without printing matching values.

## Acceptance Criteria

The branch is acceptable only when all of the following are true:

1. The full deterministic suite passes with no unexpected skips.
2. The real DeepSeek tool-call smoke test completes when explicitly enabled.
3. `.env` mode selection survives `Start.cmd` startup semantics.
4. All reproduced unresolved-error cases return `incomplete` with complete
   evidence.
5. Credential persistence tests prove the response, trace, session, runtime
   file, and ZIP contain no supplied secret.
6. The browser key disappears after Clear and after page reload.
7. `git diff --check`, dependency checks, package build, archive extraction,
   and extracted-package tests pass.
8. `Theory 1/report.md` remains unchanged.

## Limitations

Python cannot guarantee physical zeroization of immutable strings from process
memory. This design instead prevents durable storage, removes references at the
end of the request/page lifetime, and avoids all logging and tracing paths.
Deleting the user's original chat message is outside repository control; the
repository and generated runtime artifacts must contain no copy of that value.
