"""Security tests for SQL tool parameter validation."""

from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

import pytest

from src.security.tool_input_validation import (
    MAX_TOOL_INTEGER_BITS,
    MAX_TOOL_PARAMETER_NAME_LENGTH,
    MAX_TOOL_PARAMETER_TOTAL_SIZE,
    MAX_TOOL_PARAMETER_VALUE_LENGTH,
    MAX_TOOL_PARAMETERS,
    validate_sql_parameters,
)


def test_valid_scalar_parameters_are_accepted():
    parameters = {
        "customer_id": 10,
        "customer_name": "Alice",
        "active": True,
        "score": 98.5,
        "optional_value": None,
        "balance": Decimal("125.50"),
        "created_date": date(2026, 1, 1),
        "created_at": datetime(2026, 1, 1, 12, 30),
        "created_time": time(12, 30),
        "external_id": UUID("12345678-1234-5678-1234-567812345678"),
        "binary_value": b"abc",
    }

    assert validate_sql_parameters(parameters) == parameters


def test_empty_parameter_dictionary_is_accepted():
    assert validate_sql_parameters({}) == {}


@pytest.mark.parametrize("parameters", [[], "invalid", 123])
def test_non_dictionary_parameters_are_rejected(parameters):
    with pytest.raises(TypeError):
        validate_sql_parameters(parameters)


def test_too_many_parameters_are_rejected():
    parameters = {
        f"parameter_{index}": index
        for index in range(MAX_TOOL_PARAMETERS + 1)
    }

    with pytest.raises(ValueError):
        validate_sql_parameters(parameters)


@pytest.mark.parametrize(
    "name",
    [
        "",
        "invalid-name",
        "invalid name",
        "123parameter",
        "parameter.name",
        "a" * (MAX_TOOL_PARAMETER_NAME_LENGTH + 1),
    ],
)
def test_invalid_parameter_names_are_rejected(name):
    with pytest.raises(ValueError):
        validate_sql_parameters({name: "value"})


def test_non_string_parameter_name_is_rejected():
    with pytest.raises(TypeError):
        validate_sql_parameters({123: "value"})


def test_parameter_value_length_is_bounded():
    with pytest.raises(ValueError):
        validate_sql_parameters(
            {"description": "x" * (MAX_TOOL_PARAMETER_VALUE_LENGTH + 1)}
        )


def test_combined_parameter_size_is_bounded():
    parameters = {
        f"p{index}": "x" * 12_000
        for index in range(87)
    }
    parameters["last"] = "y" * 4_577

    with pytest.raises(ValueError):
        validate_sql_parameters(parameters)


def test_exact_combined_size_limit_is_accepted():
    parameters = {
        f"p{index}": "x" * 12_000
        for index in range(87)
    }
    parameters["last"] = "y" * (
        MAX_TOOL_PARAMETER_TOTAL_SIZE - 87 * 12_000
    )

    validated = validate_sql_parameters(parameters)

    assert sum(len(value) for value in validated.values()) == (
        MAX_TOOL_PARAMETER_TOTAL_SIZE
    )


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        Decimal("NaN"),
        Decimal("Infinity"),
    ],
)
def test_non_finite_numeric_values_are_rejected(value):
    with pytest.raises(ValueError):
        validate_sql_parameters({"amount": value})


def test_oversized_integer_is_rejected():
    value = 1 << MAX_TOOL_INTEGER_BITS

    with pytest.raises(ValueError):
        validate_sql_parameters({"amount": value})


@pytest.mark.parametrize(
    "value",
    [
        [],
        {},
        {"nested": "value"},
        object(),
        complex(1, 2),
    ],
)
def test_nested_and_unsupported_values_are_rejected(value):
    with pytest.raises(TypeError):
        validate_sql_parameters({"value": value})


def test_validated_parameters_are_returned_as_a_new_dictionary():
    original = {"customer_id": 10}

    validated = validate_sql_parameters(original)

    assert validated == original
    assert validated is not original
