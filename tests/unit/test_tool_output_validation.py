"""Security tests for bounded and normalized tool outputs."""

from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

import pytest

from src.security.tool_output_validation import (
    MAX_OUTPUT_COLLECTION_ITEMS,
    MAX_OUTPUT_DEPTH,
    MAX_OUTPUT_INTEGER_BITS,
    MAX_OUTPUT_STRING_LENGTH,
    MAX_SQL_OUTPUT_COLUMNS,
    MAX_SQL_OUTPUT_ROWS,
    validate_sql_tool_output,
    validate_tool_output,
)


def valid_sql_result():
    return {
        "success": True,
        "is_read_only": True,
        "query": "SELECT id FROM tasks",
        "tables_used": ["tasks"],
        "row_count": 1,
        "truncated": False,
        "rows": [{"id": 1}],
    }


def test_valid_nested_output_is_accepted():
    result = {"items": [1, "safe", None, {"active": True}]}

    assert validate_tool_output(result) == result


def test_supported_special_values_are_normalized():
    result = {
        "amount": Decimal("125.50"),
        "date": date(2026, 12, 15),
        "datetime": datetime(2026, 12, 15, 10, 30),
        "time": time(10, 30),
        "uuid": UUID("12345678-1234-5678-1234-567812345678"),
        "binary": b"abc",
    }

    normalized = validate_tool_output(result)

    assert normalized["amount"] == "125.50"
    assert normalized["date"] == "2026-12-15"
    assert normalized["datetime"] == "2026-12-15T10:30:00"
    assert normalized["time"] == "10:30:00"
    assert normalized["uuid"] == "12345678-1234-5678-1234-567812345678"
    assert normalized["binary"] == "YWJj"


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_floats_are_rejected(value):
    with pytest.raises(ValueError):
        validate_tool_output({"value": value})


def test_non_finite_decimal_is_rejected():
    with pytest.raises(ValueError):
        validate_tool_output({"value": Decimal("NaN")})


def test_unsupported_object_is_rejected():
    with pytest.raises(TypeError):
        validate_tool_output({"value": object()})


def test_non_string_dictionary_key_is_rejected():
    with pytest.raises(TypeError):
        validate_tool_output({123: "value"})


def test_oversized_string_is_rejected():
    with pytest.raises(ValueError):
        validate_tool_output("x" * (MAX_OUTPUT_STRING_LENGTH + 1))


def test_total_output_size_is_bounded():
    result = {
        f"field_{index}": "x" * 12_000
        for index in range(87)
    }
    result["last"] = "y" * 10_000

    with pytest.raises(ValueError):
        validate_tool_output(result)


def test_too_deep_output_is_rejected():
    result = "value"

    for _ in range(MAX_OUTPUT_DEPTH + 1):
        result = [result]

    with pytest.raises(ValueError):
        validate_tool_output(result)


def test_too_many_list_items_are_rejected():
    with pytest.raises(ValueError):
        validate_tool_output([0] * (MAX_OUTPUT_COLLECTION_ITEMS + 1))


def test_too_many_dictionary_items_are_rejected():
    result = {
        f"field_{index}": index
        for index in range(MAX_OUTPUT_COLLECTION_ITEMS + 1)
    }

    with pytest.raises(ValueError):
        validate_tool_output(result)


def test_oversized_integer_is_rejected():
    value = 1 << MAX_OUTPUT_INTEGER_BITS

    with pytest.raises(ValueError):
        validate_tool_output(value)


def test_valid_sql_output_is_accepted_and_normalized():
    result = valid_sql_result()
    result["rows"][0]["amount"] = Decimal("125.50")

    validated = validate_sql_tool_output(result)

    assert validated["success"] is True
    assert validated["rows"][0]["amount"] == "125.50"


@pytest.mark.parametrize("result", [None, [], "invalid", 123])
def test_non_dictionary_sql_output_is_rejected(result):
    with pytest.raises(TypeError):
        validate_sql_tool_output(result)


def test_missing_sql_output_field_is_rejected():
    result = valid_sql_result()
    del result["rows"]

    with pytest.raises(ValueError):
        validate_sql_tool_output(result)


def test_unexpected_sql_output_field_is_rejected():
    result = valid_sql_result()
    result["extra"] = "unexpected"

    with pytest.raises(ValueError):
        validate_sql_tool_output(result)


def test_unsuccessful_sql_output_is_rejected():
    result = valid_sql_result()
    result["success"] = False

    with pytest.raises(ValueError):
        validate_sql_tool_output(result)


def test_non_read_only_sql_output_is_rejected():
    result = valid_sql_result()
    result["is_read_only"] = False

    with pytest.raises(ValueError):
        validate_sql_tool_output(result)


@pytest.mark.parametrize("query", ["", "   ", None, 123])
def test_invalid_sql_query_is_rejected(query):
    result = valid_sql_result()
    result["query"] = query

    with pytest.raises(ValueError):
        validate_sql_tool_output(result)


@pytest.mark.parametrize("tables", ["tasks", None, [123], [""]])
def test_invalid_tables_used_is_rejected(tables):
    result = valid_sql_result()
    result["tables_used"] = tables

    with pytest.raises((TypeError, ValueError)):
        validate_sql_tool_output(result)


@pytest.mark.parametrize("row_count", [True, -1, 1.0, "1"])
def test_invalid_sql_row_count_is_rejected(row_count):
    result = valid_sql_result()
    result["row_count"] = row_count

    with pytest.raises(ValueError):
        validate_sql_tool_output(result)


def test_inconsistent_sql_row_count_is_rejected():
    result = valid_sql_result()
    result["row_count"] = 2

    with pytest.raises(ValueError):
        validate_sql_tool_output(result)


@pytest.mark.parametrize("truncated", [0, 1, "false", None])
def test_invalid_truncation_flag_is_rejected(truncated):
    result = valid_sql_result()
    result["truncated"] = truncated

    with pytest.raises(TypeError):
        validate_sql_tool_output(result)


@pytest.mark.parametrize("rows", ["invalid", None, [1], [None]])
def test_invalid_sql_rows_are_rejected(rows):
    result = valid_sql_result()
    result["rows"] = rows
    result["row_count"] = len(rows) if isinstance(rows, list) else 0

    with pytest.raises((TypeError, ValueError)):
        validate_sql_tool_output(result)


def test_too_many_sql_rows_are_rejected():
    result = valid_sql_result()
    result["rows"] = [{"id": index} for index in range(MAX_SQL_OUTPUT_ROWS + 1)]
    result["row_count"] = len(result["rows"])

    with pytest.raises(ValueError):
        validate_sql_tool_output(result)


def test_too_many_sql_columns_are_rejected():
    result = valid_sql_result()
    result["rows"] = [
        {
            f"column_{index}": index
            for index in range(MAX_SQL_OUTPUT_COLUMNS + 1)
        }
    ]
    result["row_count"] = 1

    with pytest.raises(ValueError):
        validate_sql_tool_output(result)


def test_non_string_sql_column_name_is_rejected():
    result = valid_sql_result()
    result["rows"] = [{123: "invalid"}]

    with pytest.raises(TypeError):
        validate_sql_tool_output(result)


def test_unsupported_sql_row_value_is_rejected():
    result = valid_sql_result()
    result["rows"] = [{"value": object()}]

    with pytest.raises(TypeError):
        validate_sql_tool_output(result)
