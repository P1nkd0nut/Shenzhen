from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter
from typing import Any, Callable

from pydantic import BaseModel, ValidationError

from .models import (
    CalculateQuoteInput,
    FetchCustomerMemoriesInput,
    GetCustomerHistoryInput,
    QueryInventoryInput,
    RememberCustomerFactInput,
    ToolResult,
)
from . import tools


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
    def __init__(self, definitions: dict[str, ToolDefinition]) -> None:
        self.definitions = definitions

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
                started,
            )

        if context.role not in definition.roles:
            return self._error(
                "permission_denied",
                f"Role '{context.role}' cannot call '{name}'",
                context,
                started,
            )

        if definition.side_effect and not context.confirmed:
            return self._error(
                "confirmation_required",
                f"Tool '{name}' changes stored data and requires confirmation",
                context,
                started,
            )

        try:
            validated = definition.input_model.model_validate(arguments)
            result = definition.function(**validated.model_dump(exclude_none=True))
            if isinstance(result, dict) and "error" in result:
                return self._error(
                    "business_error",
                    str(result["error"]),
                    context,
                    started,
                )
            return ToolResult(
                ok=True,
                data=result,
                request_id=context.request_id,
                duration_ms=self._duration(started),
            )
        except ValidationError as exc:
            return self._error(
                "validation_error",
                str(exc),
                context,
                started,
            )
        except PermissionError as exc:
            return self._error(
                "permission_denied",
                str(exc),
                context,
                started,
            )
        except ValueError as exc:
            return self._error(
                "business_error",
                str(exc),
                context,
                started,
            )
        except TimeoutError as exc:
            return self._error(
                "timeout",
                str(exc),
                context,
                started,
                retryable=True,
            )
        except Exception as exc:
            return self._error(
                "system_error",
                f"{exc.__class__.__name__}: {exc}",
                context,
                started,
            )

    @staticmethod
    def _duration(started: float) -> float:
        return round((perf_counter() - started) * 1000, 3)

    def _error(
        self,
        code: str,
        message: str,
        context: ExecutionContext,
        started: float,
        *,
        retryable: bool = False,
    ) -> ToolResult:
        return ToolResult(
            ok=False,
            error_code=code,
            message=message,
            retryable=retryable,
            request_id=context.request_id,
            duration_ms=self._duration(started),
        )


def build_default_executor() -> ToolExecutor:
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
            function=tools.fetch_customer_memories,
            input_model=FetchCustomerMemoriesInput,
            description="Read saved customer preferences.",
        ),
        "remember_customer_fact": ToolDefinition(
            name="remember_customer_fact",
            function=tools.remember_customer_fact,
            input_model=RememberCustomerFactInput,
            side_effect=True,
            description="Save a customer preference after confirmation.",
        ),
    }
    return ToolExecutor(definitions)
