from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _uppercase_if_string(value: Any) -> Any:
    return value.upper() if isinstance(value, str) else value


class AgentStatus(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"
    INCOMPLETE = "incomplete"
    CONFIRMATION_REQUIRED = "confirmation_required"


class QueryInventoryInput(StrictModel):
    product_id: str = Field(pattern=r"^P\d+$")
    warehouse_id: str | None = None

    @field_validator("product_id", mode="before")
    @classmethod
    def normalize_product_id(cls, value: Any) -> Any:
        return _uppercase_if_string(value)


class GetCustomerHistoryInput(StrictModel):
    customer_id: str = Field(pattern=r"^C\d+$")

    @field_validator("customer_id", mode="before")
    @classmethod
    def normalize_customer_id(cls, value: Any) -> Any:
        return _uppercase_if_string(value)


class QuoteItem(StrictModel):
    product_id: str = Field(pattern=r"^P\d+$")
    quantity: int = Field(ge=1)

    @field_validator("product_id", mode="before")
    @classmethod
    def normalize_product_id(cls, value: Any) -> Any:
        return _uppercase_if_string(value)


class CalculateQuoteInput(StrictModel):
    items: list[QuoteItem]
    customer_id: str = Field(pattern=r"^C\d+$")
    discount_code: str | None = None

    @field_validator("customer_id", mode="before")
    @classmethod
    def normalize_customer_id(cls, value: Any) -> Any:
        return _uppercase_if_string(value)

    @field_validator("discount_code")
    @classmethod
    def validate_discount_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.upper()
        if normalized not in {"DISCOUNT10", "DISCOUNT20"}:
            raise ValueError(f"Discount code '{normalized}' is invalid")
        return normalized

    @model_validator(mode="after")
    def require_items(self) -> "CalculateQuoteInput":
        if not self.items:
            raise ValueError("Quote must contain at least one item")
        return self


class FetchCustomerMemoriesInput(GetCustomerHistoryInput):
    pass


class RememberCustomerFactInput(GetCustomerHistoryInput):
    fact: str = Field(min_length=1, max_length=500)


class CreateSupportTicketInput(GetCustomerHistoryInput):
    reason: str = Field(min_length=3, max_length=500)
    priority: Literal["low", "medium", "high"] = "medium"
    related_products: list[str] = Field(default_factory=list)


class ToolResult(StrictModel):
    ok: bool
    data: dict[str, Any] | None = None
    error_code: str | None = None
    message: str | None = None
    retryable: bool = False
    request_id: str | None = None
    duration_ms: float = 0.0
    attempt: int = 1
