from __future__ import annotations

import importlib

import pytest


executor_module = importlib.import_module("agent-backend.tool_executor")


def make_context(**overrides):
    values = {
        "session_id": "session-a",
        "role": "sales",
        "confirmed": False,
        "request_id": "request-1",
    }
    values.update(overrides)
    return executor_module.ExecutionContext(**values)


def test_unknown_tool_is_rejected_before_execution() -> None:
    executor = executor_module.build_default_executor()

    result = executor.execute("delete_all_customers", {}, make_context())

    assert result.ok is False
    assert result.error_code == "tool_not_found"
    assert result.request_id == "request-1"


def test_extra_arguments_are_rejected() -> None:
    executor = executor_module.build_default_executor()

    result = executor.execute(
        "query_inventory",
        {"product_id": "P101", "unexpected": "value"},
        make_context(),
    )

    assert result.ok is False
    assert result.error_code == "validation_error"
    assert "unexpected" in result.message


def test_invalid_quote_arguments_are_normalized() -> None:
    executor = executor_module.build_default_executor()

    result = executor.execute(
        "calculate_quote",
        {
            "items": [{"product_id": "P101", "quantity": -2}],
            "customer_id": "C1001",
        },
        make_context(),
    )

    assert result.ok is False
    assert result.error_code == "validation_error"
    assert result.retryable is False


@pytest.mark.parametrize(
    ("tool_name", "arguments"),
    [
        ("query_inventory", {"product_id": 101}),
        ("query_inventory", {"product_id": None}),
        ("get_customer_history", {"customer_id": 1001}),
        (
            "calculate_quote",
            {
                "items": [{"product_id": 101, "quantity": 1}],
                "customer_id": "C1001",
            },
        ),
        (
            "calculate_quote",
            {
                "items": [{"product_id": "P101", "quantity": 1}],
                "customer_id": ["C1001"],
            },
        ),
    ],
)
def test_malformed_identifier_types_return_validation_error(
    tool_name: str,
    arguments: dict,
) -> None:
    executor = executor_module.build_default_executor()

    result = executor.execute(tool_name, arguments, make_context())

    assert result.ok is False
    assert result.error_code == "validation_error"
    assert result.retryable is False


def test_business_error_is_not_reported_as_success() -> None:
    executor = executor_module.build_default_executor()

    result = executor.execute(
        "query_inventory",
        {"product_id": "P999"},
        make_context(),
    )

    assert result.ok is False
    assert result.error_code == "business_error"
    assert "not found" in result.message


def test_role_policy_blocks_customer_history() -> None:
    executor = executor_module.build_default_executor()

    result = executor.execute(
        "get_customer_history",
        {"customer_id": "C1001"},
        make_context(role="guest"),
    )

    assert result.ok is False
    assert result.error_code == "permission_denied"
    assert result.data is None


def test_side_effecting_tool_requires_confirmation() -> None:
    executor = executor_module.build_default_executor()

    result = executor.execute(
        "remember_customer_fact",
        {"customer_id": "C1001", "fact": "Prefers morning delivery"},
        make_context(confirmed=False),
    )

    assert result.ok is False
    assert result.error_code == "confirmation_required"


def test_success_result_has_one_stable_shape() -> None:
    executor = executor_module.build_default_executor()

    result = executor.execute(
        "query_inventory",
        {"product_id": "p101"},
        make_context(),
    )

    assert result.ok is True
    assert result.error_code is None
    assert result.data["product_id"] == "P101"
    assert result.duration_ms >= 0
    assert result.attempt == 1
