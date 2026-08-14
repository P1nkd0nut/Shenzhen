from __future__ import annotations

import json
import os
import re
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Protocol, Sequence

from openai import OpenAI


FINAL_STATUS_PATTERN = re.compile(
    r"(?:^|\r?\n)\s*STATUS:\s*"
    r"(completed|failed|blocked)"
    r"\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ModelTurn:
    content: str | None = None
    decision: str | None = None
    tool_calls: tuple[ToolCall, ...] = ()
    status: str | None = None

    def to_message(self) -> dict[str, Any]:
        message: dict[str, Any] = {
            "role": "assistant",
            "content": self.content,
        }
        if self.tool_calls:
            message["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.name,
                        "arguments": json.dumps(call.arguments, ensure_ascii=False),
                    },
                }
                for call in self.tool_calls
            ]
        return message


class LLMClient(Protocol):
    mode: str

    def next_turn(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ModelTurn: ...


class FakeLLM:
    """A scripted model used to test the loop without network access."""

    mode = "fake"

    def __init__(self, turns: Sequence[ModelTurn]) -> None:
        self._turns = list(turns)
        self.calls: list[dict[str, Any]] = []

    def next_turn(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ModelTurn:
        self.calls.append(
            {"messages": deepcopy(messages), "tools": deepcopy(tools)}
        )
        if not self._turns:
            raise RuntimeError("FakeLLM has no scripted turn remaining")
        return self._turns.pop(0)


class DeepSeekClient:
    """OpenAI-compatible DeepSeek chat client with native function calling."""

    mode = "llm"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float = 45.0,
    ) -> None:
        resolved_key = api_key or os.getenv("DEEPSEEK_API_KEY")
        if not resolved_key:
            raise ValueError("DEEPSEEK_API_KEY is required for llm mode")
        self.model = model or os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash")
        self.client = OpenAI(
            api_key=resolved_key,
            base_url=base_url
            or os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            timeout=timeout_seconds,
        )

    def next_turn(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ModelTurn:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            extra_body={"thinking": {"type": "disabled"}},
        )
        message = response.choices[0].message
        parsed_calls: list[ToolCall] = []
        for call in message.tool_calls or []:
            try:
                arguments = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError as exc:
                raise RuntimeError(
                    f"Model returned invalid JSON for tool '{call.function.name}'"
                ) from exc
            if not isinstance(arguments, dict):
                raise RuntimeError(
                    f"Model returned non-object arguments for tool '{call.function.name}'"
                )
            parsed_calls.append(
                ToolCall(
                    id=call.id,
                    name=call.function.name,
                    arguments=arguments,
                )
            )
        decision = None
        if parsed_calls:
            names = ", ".join(call.name for call in parsed_calls)
            decision = f"Use validated tools: {names}."
        content, status = _extract_final_status(message.content)
        return ModelTurn(
            content=content,
            decision=decision,
            tool_calls=tuple(parsed_calls),
            status=status,
        )


def _extract_final_status(content: str | None) -> tuple[str | None, str | None]:
    if not content:
        return content, None

    match = FINAL_STATUS_PATTERN.search(content)
    if not match:
        return content, None

    status = re.sub(r"\s+", "_", match.group(1).lower())
    cleaned_content = content[: match.start()].rstrip()
    return cleaned_content or None, status


class DemoLLM:
    """Deterministic offline planner for demos when no API key is available."""

    mode = "demo"

    def next_turn(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ModelTurn:
        del tools
        prompt = self._latest_user_prompt(messages)
        products = list(dict.fromkeys(re.findall(r"\bP\d+\b", prompt.upper())))
        customer_match = re.search(r"\bC\d+\b", prompt.upper())
        customer_id = customer_match.group(0) if customer_match else None
        lower_prompt = prompt.lower()
        observations = self._observations(messages)
        completed = {name for name, _ in observations}

        if any(word in lower_prompt for word in ("remember", "save", "store")):
            if "remember_customer_fact" in completed:
                return ModelTurn(content=self._summarize(observations))
            if not customer_id:
                return ModelTurn(
                    content="Please provide a customer ID before saving a note.",
                    status="failed",
                )
            fact_match = re.search(
                r"(?:remember|save|store)\s+(?:that\s+)?(.+)",
                prompt,
                re.IGNORECASE,
            )
            fact = fact_match.group(1).strip() if fact_match else ""
            fact = re.sub(rf"\b{customer_id}\b", "", fact, flags=re.IGNORECASE)
            fact = fact.strip(" ,.:;-\"")
            if not fact:
                return ModelTurn(
                    content="Please provide the customer fact to save.",
                    status="failed",
                )
            return ModelTurn(
                decision="Save the customer note after explicit confirmation.",
                tool_calls=(
                    ToolCall(
                        id=f"memory-{customer_id}",
                        name="remember_customer_fact",
                        arguments={"customer_id": customer_id, "fact": fact},
                    ),
                ),
            )

        is_quote = any(
            word in lower_prompt for word in ("quote", "price", "cost", "报价")
        )
        is_ticket = any(
            word in lower_prompt for word in ("ticket", "support", "工单")
        )

        if is_quote and (not customer_id or not products):
            return ModelTurn(
                content="Please provide both a customer ID (for example C1001) and at least one product ID (for example P101).",
                status="failed",
            )

        if is_quote and not {
            "get_customer_history",
            "query_inventory",
        }.issubset(completed):
            calls: list[ToolCall] = []
            if "get_customer_history" not in completed and customer_id:
                calls.append(
                    ToolCall(
                        id=f"customer-{customer_id}",
                        name="get_customer_history",
                        arguments={"customer_id": customer_id},
                    )
                )
            if "query_inventory" not in completed:
                calls.extend(
                    ToolCall(
                        id=f"inventory-{product}",
                        name="query_inventory",
                        arguments={"product_id": product},
                    )
                    for product in products
                )
            return ModelTurn(
                decision="Check the customer and current stock before pricing.",
                tool_calls=tuple(calls),
            )

        if is_quote and "calculate_quote" not in completed:
            quantities = self._quantities(prompt, products)
            available = self._available_inventory(observations)
            quote_available = (
                "available quantity" in lower_prompt
                or "quote available" in lower_prompt
            )
            if quote_available:
                quantities = {
                    product: min(quantity, available.get(product, quantity))
                    for product, quantity in quantities.items()
                }
            discount_match = re.search(r"\bDISCOUNT(?:10|20)\b", prompt.upper())
            arguments: dict[str, Any] = {
                "items": [
                    {"product_id": product, "quantity": quantities[product]}
                    for product in products
                ],
                "customer_id": customer_id,
            }
            if discount_match:
                arguments["discount_code"] = discount_match.group(0)
            return ModelTurn(
                decision="Calculate the quote with validated quantities and pricing rules.",
                tool_calls=(
                    ToolCall(
                        id="quote-calculation",
                        name="calculate_quote",
                        arguments=arguments,
                    ),
                ),
            )

        if is_ticket and "create_support_ticket" not in completed:
            if not customer_id:
                return ModelTurn(
                    content="Please provide a customer ID for the ticket.",
                    status="failed",
                )
            return ModelTurn(
                decision="Create a support ticket after explicit confirmation.",
                tool_calls=(
                    ToolCall(
                        id="support-ticket",
                        name="create_support_ticket",
                        arguments={
                            "customer_id": customer_id,
                            "reason": f"Support requested for {', '.join(products) or 'the order'}",
                            "priority": "high" if "urgent" in lower_prompt else "medium",
                            "related_products": products,
                        },
                    ),
                ),
            )

        if not observations:
            if products:
                return ModelTurn(
                    decision="Check current inventory.",
                    tool_calls=tuple(
                        ToolCall(
                            id=f"inventory-{product}",
                            name="query_inventory",
                            arguments={"product_id": product},
                        )
                        for product in products
                    ),
                )
            if customer_id:
                return ModelTurn(
                    decision="Retrieve the authorized customer record.",
                    tool_calls=(
                        ToolCall(
                            id=f"customer-{customer_id}",
                            name="get_customer_history",
                            arguments={"customer_id": customer_id},
                        ),
                    ),
                )
            return ModelTurn(
                content="I can check inventory, review a customer, calculate a quote, save a confirmed note, or create a confirmed support ticket. Please include IDs such as P101 and C1001.",
                status="failed",
            )

        return ModelTurn(content=self._summarize(observations))

    @staticmethod
    def _latest_user_prompt(messages: list[dict[str, Any]]) -> str:
        for message in reversed(messages):
            if message.get("role") == "user":
                return str(message.get("content", ""))
        return ""

    @staticmethod
    def _observations(
        messages: list[dict[str, Any]],
    ) -> list[tuple[str, dict[str, Any]]]:
        observations: list[tuple[str, dict[str, Any]]] = []
        for message in messages:
            if message.get("role") != "tool":
                continue
            try:
                payload = json.loads(str(message.get("content", "{}")))
            except json.JSONDecodeError:
                payload = {"ok": False, "message": "Unreadable tool response"}
            observations.append((str(message.get("name", "tool")), payload))
        return observations

    @staticmethod
    def _quantities(prompt: str, products: list[str]) -> dict[str, int]:
        quantities = {product: 1 for product in products}
        for quantity, product in re.findall(
            r"\b(\d+)\s*(?:units?|pcs?)?\s*(?:of\s+)?(P\d+)\b",
            prompt,
            re.IGNORECASE,
        ):
            quantities[product.upper()] = int(quantity)
        for product, quantity in re.findall(
            r"\b(P\d+)\s*(?:x|\*|:)?\s*(\d+)\b",
            prompt,
            re.IGNORECASE,
        ):
            quantities[product.upper()] = int(quantity)
        return quantities

    @staticmethod
    def _available_inventory(
        observations: list[tuple[str, dict[str, Any]]],
    ) -> dict[str, int]:
        available: dict[str, int] = {}
        for name, payload in observations:
            if name != "query_inventory" or not payload.get("ok"):
                continue
            data = payload.get("data") or {}
            product_id = data.get("product_id")
            quantity = data.get("available")
            if isinstance(product_id, str) and isinstance(quantity, int):
                available[product_id.upper()] = quantity
        return available

    @staticmethod
    def _summarize(observations: list[tuple[str, dict[str, Any]]]) -> str:
        name, latest = observations[-1]
        if not latest.get("ok"):
            return f"The request could not be completed: {latest.get('message', 'tool error')}"
        data = latest.get("data") or {}
        if name == "calculate_quote":
            return (
                f"Quote completed for {data.get('customer_id')}: total "
                f"{data.get('total')}, valid until {data.get('valid_until')}."
            )
        if name == "query_inventory":
            return (
                f"{data.get('product_id')} has {data.get('available')} units available "
                f"at {data.get('price')} each."
            )
        if name == "get_customer_history":
            return (
                f"Customer {data.get('customer_id')} is in the "
                f"{data.get('segment')} segment."
            )
        if name == "create_support_ticket":
            return f"Support ticket {data.get('ticket_id')} was created."
        return "The requested tool operation completed successfully."
