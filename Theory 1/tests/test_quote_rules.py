from __future__ import annotations

import importlib
from datetime import date
from decimal import Decimal

import pytest


tools = importlib.import_module("agent-backend.tools")


@pytest.mark.parametrize(
    ("quantity", "subtotal", "total"),
    [
        (10, Decimal("499.90"), Decimal("449.91")),
        (20, Decimal("999.80"), Decimal("899.82")),
    ],
)
def test_quote_preserves_common_quantities_with_exact_money(
    quantity: int,
    subtotal: Decimal,
    total: Decimal,
) -> None:
    result = tools.calculate_quote(
        [{"product_id": "P101", "quantity": quantity}],
        "C1001",
        today=date(2026, 8, 14),
    )

    assert result["items"][0]["quantity"] == quantity
    assert result["subtotal"] == subtotal
    assert result["total"] == total
    assert result["valid_until"] == "2026-08-21"


@pytest.mark.parametrize("quantity", [0, -1, -20])
def test_quote_rejects_non_positive_quantity(quantity: int) -> None:
    with pytest.raises(ValueError, match="quantity"):
        tools.calculate_quote([{"product_id": "P101", "quantity": quantity}], "C1001")


def test_quote_rejects_an_empty_item_list() -> None:
    with pytest.raises(ValueError, match="at least one"):
        tools.calculate_quote([], "C1001")


def test_quote_rejects_an_unknown_customer() -> None:
    with pytest.raises(ValueError, match="Customer 'C9999' not found"):
        tools.calculate_quote([{"product_id": "P101", "quantity": 1}], "C9999")


def test_quote_rejects_an_unknown_product() -> None:
    with pytest.raises(ValueError, match="Product 'P999' not found"):
        tools.calculate_quote([{"product_id": "P999", "quantity": 1}], "C1001")


def test_quote_rejects_an_unknown_promo_code() -> None:
    with pytest.raises(ValueError, match="Discount code 'FREE100' is invalid"):
        tools.calculate_quote(
            [{"product_id": "P101", "quantity": 1}],
            "C1001",
            discount_code="FREE100",
        )


def test_quote_rejects_quantity_above_available_stock() -> None:
    with pytest.raises(ValueError, match="only 3 available"):
        tools.calculate_quote([{"product_id": "P103", "quantity": 5}], "C1001")
