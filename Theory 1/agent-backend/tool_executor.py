from __future__ import annotations

import time
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any, Callable

from pydantic import BaseModel, ValidationError

from . import tools
from .models import (
    CalculateQuoteInput,
    CreateSupportTicketInput,
    FetchCustomerMemoriesInput,
    GetCustomerHistoryInput,
    QueryInventoryInput,
    RememberCustomerFactInput,
    ToolResult,
)
from .storage import AuditStore, FailureInjector, MemoryStore, TicketStore, redact


@dataclass(frozen=True)
class ExecutionContext:
    session_id: str
    role: str = "sales"
    confirmed: bool = False
    request_id: str | None = None


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    function: Callable[..., dict[str, Any]]
    input_model: type[BaseModel]
    roles: frozenset[str] = field(default_factory=lambda: frozenset({"sales", "admin"}))
    side_effect: bool = False
    description: str = ""


class ToolExecutor:
    def __init__(
        self,
        definitions: dict[str, ToolDefinition],
        *,
        failure_injector: FailureInjector | None = None,
        audit_store: AuditStore | None = None,
        max_retries: int = 1,
        retry_delay_seconds: float = 0.0,
    ) -> None:
        self.definitions = definitions
        self.failure_injector = failure_injector or FailureInjector()
        self.audit_store = audit_store or AuditStore()
        self.max_retries = max(0, max_retries)
        self.retry_delay_seconds = max(0.0, retry_delay_seconds)

    def tool_schemas(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": definition.name,
                    "description": definition.description,
                    "parameters": definition.input_model.model_json_schema(),
                },
            }
            for definition in self.definitions.values()
        ]

    def execute(
        self,
        name: str,
        arguments: dict[str, Any],
        context: ExecutionContext,
    ) -> ToolResult:
        started = perf_counter()
        definition = self.definitions.get(name)
        if definition is None:
            return self._error(
                "tool_not_found",
                f"Tool '{name}' is not registered",
                context,
                name,
                started,
            )
        if context.role not in definition.roles:
            return self._error(
                "permission_denied",
                f"Role '{context.role}' cannot call '{name}'",
                context,
                name,
                started,
            )
        if definition.side_effect and not context.confirmed:
            return self._error(
                "confirmation_required",
                f"Tool '{name}' changes stored data and requires confirmation",
                context,
                name,
                started,
            )

        try:
            validated = definition.input_model.model_validate(arguments)
        except ValidationError as exc:
            return self._error(
                "validation_error",
                str(exc),
                context,
                name,
                started,
            )

        kwargs = validated.model_dump(exclude_none=True)
        for attempt in range(1, self.max_retries + 2):
            attempt_started = perf_counter()
            try:
                self._raise_injected_failure(context.session_id, name)
                result = definition.function(**kwargs)
                if isinstance(result, dict) and "error" in result:
                    return self._error(
                        "business_error",
                        str(result["error"]),
                        context,
                        name,
                        attempt_started,
                        attempt=attempt,
                    )
                if name == "get_customer_history" and context.role != "admin":
                    result = redact(result)
                duration_ms = self._duration(attempt_started)
                self._record(context, name, "success", attempt, duration_ms)
                return ToolResult(
                    ok=True,
                    data=result,
                    request_id=context.request_id,
                    duration_ms=duration_ms,
                    attempt=attempt,
                )
            except TimeoutError as exc:
                duration_ms = self._duration(attempt_started)
                self._record(
                    context,
                    name,
                    "timeout",
                    attempt,
                    duration_ms,
                    error_code="timeout",
                )
                if attempt <= self.max_retries:
                    if self.retry_delay_seconds:
                        time.sleep(self.retry_delay_seconds * attempt)
                    continue
                return ToolResult(
                    ok=False,
                    error_code="timeout",
                    message=str(exc),
                    retryable=True,
                    request_id=context.request_id,
                    duration_ms=duration_ms,
                    attempt=attempt,
                )
            except PermissionError as exc:
                return self._error(
                    "permission_denied",
                    str(exc),
                    context,
                    name,
                    attempt_started,
                    attempt=attempt,
                )
            except ValueError as exc:
                return self._error(
                    "business_error",
                    str(exc),
                    context,
                    name,
                    attempt_started,
                    attempt=attempt,
                )
            except Exception as exc:
                return self._error(
                    "system_error",
                    f"{exc.__class__.__name__}: {exc}",
                    context,
                    name,
                    attempt_started,
                    attempt=attempt,
                )

        raise RuntimeError("unreachable retry state")

    def _raise_injected_failure(self, session_id: str, tool_name: str) -> None:
        error_type = self.failure_injector.consume(session_id, tool_name)
        if error_type == "timeout":
            raise TimeoutError("Injected inventory timeout")
        if error_type == "auth_error":
            raise PermissionError("Injected permission failure")
        if error_type == "db_error":
            raise RuntimeError("Injected database failure")

    @staticmethod
    def _duration(started: float) -> float:
        return round((perf_counter() - started) * 1000, 3)

    def _record(
        self,
        context: ExecutionContext,
        tool_name: str,
        status: str,
        attempt: int,
        duration_ms: float,
        *,
        error_code: str | None = None,
    ) -> None:
        self.audit_store.record(
            {
                "request_id": context.request_id,
                "session_id": context.session_id,
                "tool": tool_name,
                "status": status,
                "attempt": attempt,
                "duration_ms": duration_ms,
                "error_code": error_code,
            }
        )

    def _error(
        self,
        code: str,
        message: str,
        context: ExecutionContext,
        tool_name: str,
        started: float,
        *,
        retryable: bool = False,
        attempt: int = 1,
    ) -> ToolResult:
        duration_ms = self._duration(started)
        self._record(
            context,
            tool_name,
            code,
            attempt,
            duration_ms,
            error_code=code,
        )
        return ToolResult(
            ok=False,
            error_code=code,
            message=message,
            retryable=retryable,
            request_id=context.request_id,
            duration_ms=duration_ms,
            attempt=attempt,
        )


def build_default_executor(
    *,
    memory_store: MemoryStore | None = None,
    ticket_store: TicketStore | None = None,
    failure_injector: FailureInjector | None = None,
    audit_store: AuditStore | None = None,
    max_retries: int = 1,
    retry_delay_seconds: float = 0.0,
) -> ToolExecutor:
    memories = memory_store or tools.DEFAULT_MEMORY_STORE
    tickets = ticket_store or tools.DEFAULT_TICKET_STORE
    definitions = {
        "query_inventory": ToolDefinition(
            name="query_inventory",
            function=tools.query_inventory,
            input_model=QueryInventoryInput,
            roles=frozenset({"guest", "sales", "admin"}),
            description="Check product stock and unit price.",
        ),
        "get_customer_history": ToolDefinition(
            name="get_customer_history",
            function=tools.get_customer_history,
            input_model=GetCustomerHistoryInput,
            description="Read an authorized customer's profile and order history.",
        ),
        "calculate_quote": ToolDefinition(
            name="calculate_quote",
            function=tools.calculate_quote,
            input_model=CalculateQuoteInput,
            description="Create a validated quote for available products.",
        ),
        "fetch_customer_memories": ToolDefinition(
            name="fetch_customer_memories",
            function=lambda customer_id: tools.fetch_customer_memories(
                customer_id, store=memories
            ),
            input_model=FetchCustomerMemoriesInput,
            description="Read saved customer preferences.",
        ),
        "remember_customer_fact": ToolDefinition(
            name="remember_customer_fact",
            function=lambda customer_id, fact: tools.remember_customer_fact(
                customer_id, fact, store=memories
            ),
            input_model=RememberCustomerFactInput,
            side_effect=True,
            description="Save a customer preference after confirmation.",
        ),
        "create_support_ticket": ToolDefinition(
            name="create_support_ticket",
            function=lambda customer_id, reason, priority="medium", related_products=None: (
                tools.create_support_ticket(
                    customer_id,
                    reason,
                    priority,
                    related_products,
                    store=tickets,
                )
            ),
            input_model=CreateSupportTicketInput,
            side_effect=True,
            description="Create a customer support ticket after confirmation.",
        ),
    }
    return ToolExecutor(
        definitions,
        failure_injector=failure_injector,
        audit_store=audit_store,
        max_retries=max_retries,
        retry_delay_seconds=retry_delay_seconds,
    )
