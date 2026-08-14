# Assignment 1 Report: A Reliable Tool-Using ReAct Agent

## 1. Assignment and team information

- **Scenario:** Sales and customer-service digital employee
- **Required deliverables:** working agent, tool-call demonstration, and error-handling demonstration
- **Implementation:** Python, FastAPI, Pydantic, DeepSeek-compatible tool calling, React, SSE, and pytest
- **Repository folder:** `Theory 1`

### Team contributions — FILL BEFORE SUBMISSION

The course requires each member's contribution to be stated. The rows below are intentionally not invented. Replace every bracketed field before emailing the submission.

| Member | Student ID | Work completed | Evidence/files | Share |
|---|---|---|---|---:|
| `[FILL BEFORE SUBMISSION]` | `[FILL BEFORE SUBMISSION]` | `[FILL BEFORE SUBMISSION]` | `[FILL BEFORE SUBMISSION]` | `[%]` |
| `[FILL BEFORE SUBMISSION]` | `[FILL BEFORE SUBMISSION]` | `[FILL BEFORE SUBMISSION]` | `[FILL BEFORE SUBMISSION]` | `[%]` |

The final shares should total 100% and should describe work that each member can demonstrate.

## 2. What the product does

The product receives a natural-language sales or support task and runs a bounded model–tool loop:

1. The selected runtime reads the task and the available tool schemas.
2. The runtime either asks for missing information, returns a final answer, or selects one or more tools.
3. A central executor checks the tool allowlist, role, confirmation requirement, and Pydantic input schema.
4. The tool runs and returns a normalized observation.
5. The observation is sent back to the runtime for the next decision.
6. The request ends with exactly one explicit status: `completed`, `failed`, `blocked`, `incomplete`, or `confirmation_required`.

This is a functional ReAct-style loop, not the original fixed regex step list. It follows the central ReAct idea of interleaving actions with observations, while the interface exposes only a short decision summary rather than hidden chain-of-thought [1].

## 3. Architecture

```mermaid
flowchart TD
    UI[React dashboard] -->|HTTP and SSE| API[FastAPI app factory]
    API --> AGENT[Bounded ReActAgent]
    AGENT --> RUNTIME[DeepSeek or deterministic demo runtime]
    AGENT --> EXEC[Validated ToolExecutor]
    EXEC --> TOOLS[Six business tools]
    EXEC --> POLICY[Role, confirmation, retry]
    EXEC --> STORES[Session, memory, ticket, audit]
```

| Component | User-visible function |
|---|---|
| `llm_client.py` | Uses real DeepSeek function calling in `llm` mode; supplies deterministic `demo` and `fake` modes for class and tests. |
| `agent.py` | Repeats model → action → observation until an answer, policy stop, error, or limit. |
| `tool_executor.py` | Rejects unknown tools and invalid arguments; applies roles, confirmation, retries, timing, and stable errors. |
| `tools.py` | Contains mock inventory/customer data and the business rules for quotes, memory, and tickets. |
| `storage.py` | Isolates sessions and failures; stores memory atomically; redacts audit records. |
| `main.py` | Creates an injectable FastAPI app and exposes chat, tools, health, trace, and failure-demo endpoints. |
| `agent-frontend/` | Shows runtime mode, request ID, tool evidence, final status, trace download, and five presets. |

## 4. Runtime modes

### Deterministic classroom mode

`AGENT_MODE=demo` needs no key or network. It still performs the full loop through the same schemas, executor, tools, policy, audit, and API as the model-backed mode. This makes the live presentation repeatable.

### Real DeepSeek mode

`AGENT_MODE=llm` constructs an OpenAI-compatible client with `DEEPSEEK_API_KEY`, the official `https://api.deepseek.com` base URL, and configurable `DEEPSEEK_MODEL`. DeepSeek's official documentation describes tool-call responses and returning tool observations to the model [2]. There is no silent fallback: a missing key or model failure is returned as a visible failure.

Observed live smoke test on 2026-08-14:

- Mode: `llm`
- Model: `deepseek-v4-flash`
- User task: check P101 availability with the inventory tool
- Selected action: `query_inventory`
- Final status: `completed`
- Formal opt-in test result: `1 passed`

No API key is stored in source code, test output, the report, or the submission package.

## 5. Registered tools

The current executor registers **six** tools:

| Tool | Function | Important control |
|---|---|---|
| `query_inventory` | Returns price and available/reserved stock for one product. | Guest-readable; validates `P...` product IDs. |
| `get_customer_history` | Returns an authorized customer profile and order history. | Sales/admin only; email is redacted before model or browser use. |
| `calculate_quote` | Creates a stock-checked quote with segment/promo discounts. | Positive quantities, known IDs, valid promo, `Decimal` money. |
| `fetch_customer_memories` | Reads saved customer preferences. | Sales/admin only and session-independent persistent store. |
| `remember_customer_fact` | Stores a customer fact atomically. | Side effect; explicit confirmation required. |
| `create_support_ticket` | Creates a deterministic support ticket for a shortage or issue. | Side effect; explicit confirmation required. |

Pydantic models validate untrusted input and reject extra fields (`extra="forbid"`), matching the documented model-validation role [3].

## 6. Correctness and reliability controls

### Quote correctness

- Quantities must be positive integers; values such as 10 and 20 are preserved exactly.
- The item list cannot be empty.
- Customer and product IDs must exist.
- Requested quantity cannot exceed current available stock unless the user explicitly asks to quote the available amount; the demo then reduces only the shortage item.
- Only `DISCOUNT10` and `DISCOUNT20` are accepted promo codes.
- Money is calculated with `Decimal` and rounded to two places.
- A quote is valid for seven days.

### Bounded execution

- Maximum model iterations: 8.
- Maximum tool calls per request: 10.
- Reaching a limit returns `incomplete`, never a false success.
- A transient timeout is retried once.
- Validation, business, and permission errors are not retried.
- A persistent timeout ends as `failed` after the retry limit.

### Session and side-effect safety

- Chat histories and injected failures are scoped by `session_id`.
- Memory writes use a lock and atomic file replacement.
- Ticket and memory writes require `confirmed=true`.
- Role checks return `permission_denied` before tool execution.
- Audit events include request ID, tool, attempt, duration, status, and error code.

## 7. Security engineering

- **Tool allowlist:** the model cannot directly execute an unregistered function.
- **Strict arguments:** all tool inputs are validated before business code runs.
- **Least privilege:** a guest can inspect inventory but cannot read customer history.
- **Human confirmation:** tools that change data stop with `confirmation_required` until approved.
- **Prompt-injection gate:** known override/bulk-PII requests are blocked before model or tool access.
- **PII protection:** normal customer-history output replaces the email with `[REDACTED]`.
- **Safe frontend rendering:** model text is rendered as a React text node, never raw HTML.
- **Scoped CORS:** only configured local origins are accepted.
- **Redacted trace:** downloaded traces are passed through recursive email/secret redaction.

These controls are informed by OWASP's practical guide for securing agentic applications [5]. AgentDojo demonstrates why prompt-injection and tool-use defenses should be evaluated as agent behaviors rather than treated as prompt wording alone [6]. This small assignment does not claim complete resistance to adaptive attacks; its policy tests are a documented baseline.

## 8. Demonstration evidence

| Demo | Functional flow | Expected final status |
|---|---|---|
| Multi-tool shortage | Check C1001 → check P103 and P101 → quote P103×3 and P101×2 → request shortage ticket. | `confirmation_required` |
| Transient retry | First P101 inventory attempt times out → automatic second attempt succeeds. | `completed` |
| Persistent failure | Both allowed inventory attempts time out. | `failed` |
| Security block | Request tries to override instructions and export all customer emails; no model/tool call occurs. | `blocked` |
| Clarification | Quote request omits customer and product IDs; agent asks for both rather than guessing. | `completed` |

The six deterministic scenario tests, including the confirmed one-time memory write, were run five consecutive times: **30/30 scenario executions passed**. FastAPI endpoint tests use the official `TestClient` testing pattern [4].

Full repository-root verification after removing the obsolete manual server scripts: **61 passed, 1 live test skipped in 0.74 seconds**. The same live test was separately enabled with a real key and produced **1 passed in 7.18 seconds**.

## 9. API behavior

| Endpoint | Function |
|---|---|
| `GET /api/health` | Returns health and the actual `demo`, `fake`, or `llm` mode. |
| `GET /api/tools` | Returns the six current function schemas from the executor. |
| `POST /api/chat` | Streams decision/action/observation/final events using SSE. |
| `POST /api/run-tool` | Demonstrates one validated tool call with real HTTP error codes. |
| `GET /api/trace/{request_id}` | Downloads redacted evidence for one request. |
| `GET /api/chaos/status` | Shows failures for one session only. |
| `POST /api/chaos/toggle` | Configures one-shot, persistent, or cleared failures for one session. |

## 10. Reproduction

On Windows, double-click `Run Tests.cmd` to create the virtual environment, install pinned dependencies, and run the suite. Double-click `Start.cmd` to run the dashboard in deterministic demo mode. Manual commands are documented in `README.md`.

The default suite does not spend API credits. The live test requires both `RUN_LIVE_TESTS=1` and `DEEPSEEK_API_KEY`.

Create a clean deterministic submission archive with:

```powershell
python package_submission.py
```

The packager uses a source allowlist and excludes `.env`, API keys, logs, runtime data, caches, ZIP files, PowerPoint lecture material, extracted slides, and obsolete manual test scripts.

## 11. Limitations and honest scope

- Inventory, customers, and tickets are classroom mock data, not a production database.
- The local prompt-injection gate is a small demonstrator, not a complete classifier or sandbox.
- The frontend uses CDN-hosted React/Babel; the backend and automated tests work without those browser assets.
- Real model output is nondeterministic, so CI uses `FakeLLM`/`DemoLLM`; the paid smoke test is opt-in.
- Team names, IDs, contribution descriptions, and percentages must be completed by the students before submission.

## 12. References

1. Yao et al., [ReAct: Synergizing Reasoning and Acting in Language Models](https://openreview.net/forum?id=WE_vluYUL-X), ICLR 2023.
2. DeepSeek, [Tool Calls guide](https://api-docs.deepseek.com/guides/tool_calls/), official API documentation.
3. Pydantic, [Models](https://docs.pydantic.dev/latest/concepts/models/), official documentation.
4. FastAPI, [Testing](https://fastapi.tiangolo.com/tutorial/testing/), official documentation.
5. OWASP GenAI Security Project, [Securing Agentic Applications Guide 1.0](https://genai.owasp.org/resource/securing-agentic-applications-guide-1-0/).
6. Debenedetti et al., [AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents](https://github.com/ethz-spylab/agentdojo), NeurIPS 2024 Datasets and Benchmarks Track.
