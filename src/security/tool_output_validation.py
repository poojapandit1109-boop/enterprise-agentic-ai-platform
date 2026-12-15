"""Reusable validation for untrusted tool outputs."""

import base64
import math
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any
from uuid import UUID

MAX_OUTPUT_DEPTH = 8
MAX_OUTPUT_COLLECTION_ITEMS = 1_000
MAX_OUTPUT_STRING_LENGTH = 12_000
MAX_OUTPUT_TOTAL_SIZE = 1_048_576
MAX_OUTPUT_INTEGER_BITS = 4_096

MAX_SQL_OUTPUT_ROWS = 100
MAX_SQL_OUTPUT_COLUMNS = 100
MAX_SQL_OUTPUT_TABLES = 100

SUPPORTED_SQL_SCALAR_TYPES = (
    datetime,
    date,
    time,
    Decimal,
    UUID,
    bytes,
)


def validate_tool_output(value: Any) -> Any:
    """Validate and normalize a bounded JSON-compatible tool result."""

    budget = {"total_size": 0}

    def normalize(item: Any, depth: int) -> Any:
        if depth > MAX_OUTPUT_DEPTH:
            raise ValueError("Tool output exceeds the maximum nesting depth.")

        if item is None or isinstance(item, bool):
            return item

        if isinstance(item, int):
            if item.bit_length() > MAX_OUTPUT_INTEGER_BITS:
                raise ValueError("Tool output integer is too large.")
            return item

        if isinstance(item, float):
            if not math.isfinite(item):
                raise ValueError("Tool output floats must be finite.")
            return item

        if isinstance(item, str):
            if len(item) > MAX_OUTPUT_STRING_LENGTH:
                raise ValueError("Tool output string exceeds the maximum length.")

            budget["total_size"] += len(item.encode("utf-8"))
            if budget["total_size"] > MAX_OUTPUT_TOTAL_SIZE:
                raise ValueError("Tool output exceeds the total size limit.")

            return item

        if isinstance(item, bytes):
            if len(item) > MAX_OUTPUT_STRING_LENGTH:
                raise ValueError("Tool output bytes exceed the maximum length.")

            encoded = base64.b64encode(item).decode("ascii")
            budget["total_size"] += len(encoded)

            if budget["total_size"] > MAX_OUTPUT_TOTAL_SIZE:
                raise ValueError("Tool output exceeds the total size limit.")

            return encoded

        if isinstance(item, Decimal):
            if not item.is_finite():
                raise ValueError("Tool output decimals must be finite.")
            return normalize(str(item), depth)

        if isinstance(item, datetime):
            return normalize(item.isoformat(), depth)

        if isinstance(item, (date, time)):
            return normalize(item.isoformat(), depth)

        if isinstance(item, UUID):
            return normalize(str(item), depth)

        if isinstance(item, dict):
            if len(item) > MAX_OUTPUT_COLLECTION_ITEMS:
                raise ValueError("Tool output dictionary has too many entries.")

            normalized = {}

            for key, nested_value in item.items():
                if not isinstance(key, str):
                    raise TypeError("Tool output dictionary keys must be strings.")

                normalized_key = normalize(key, depth + 1)

                if normalized_key in normalized:
                    raise ValueError("Tool output contains duplicate normalized keys.")

                normalized[normalized_key] = normalize(
                    nested_value,
                    depth + 1,
                )

            return normalized

        if isinstance(item, list):
            if len(item) > MAX_OUTPUT_COLLECTION_ITEMS:
                raise ValueError("Tool output list has too many entries.")

            return [
                normalize(nested_value, depth + 1)
                for nested_value in item
            ]

        raise TypeError(
            f"Unsupported tool output type: {type(item).__name__}."
        )

    return normalize(value, 0)


def validate_sql_tool_output(result: Any) -> dict[str, Any]:
    """Validate the SQL tool result contract before storing it in agent state."""

    if not isinstance(result, dict):
        raise TypeError("SQL tool output must be a dictionary.")

    required_fields = {
        "success",
        "is_read_only",
        "query",
        "tables_used",
        "row_count",
        "truncated",
        "rows",
    }

    if set(result) != required_fields:
        raise ValueError("SQL tool output fields do not match the expected contract.")

    if result["success"] is not True:
        raise ValueError("SQL tool output must indicate success.")

    if result["is_read_only"] is not True:
        raise ValueError("SQL tool output must confirm read-only execution.")

    query = result["query"]
    if (
        not isinstance(query, str)
        or not query.strip()
        or len(query) > MAX_OUTPUT_STRING_LENGTH
    ):
        raise ValueError("SQL tool output query is invalid.")

    tables_used = result["tables_used"]
    if not isinstance(tables_used, list):
        raise TypeError("SQL tool output tables_used must be a list.")

    if len(tables_used) > MAX_SQL_OUTPUT_TABLES:
        raise ValueError("SQL tool output contains too many table names.")

    if any(
        not isinstance(table, str)
        or not table.strip()
        or len(table) > MAX_OUTPUT_STRING_LENGTH
        for table in tables_used
    ):
        raise ValueError("SQL tool output contains an invalid table name.")

    row_count = result["row_count"]
    if (
        not isinstance(row_count, int)
        or isinstance(row_count, bool)
        or row_count < 0
        or row_count > MAX_SQL_OUTPUT_ROWS
    ):
        raise ValueError("SQL tool output row_count is invalid.")

    if not isinstance(result["truncated"], bool):
        raise TypeError("SQL tool output truncated must be a boolean.")

    rows = result["rows"]
    if not isinstance(rows, list):
        raise TypeError("SQL tool output rows must be a list.")

    if len(rows) > MAX_SQL_OUTPUT_ROWS:
        raise ValueError("SQL tool output contains too many rows.")

    for row in rows:
        if not isinstance(row, dict):
            raise TypeError("Each SQL result row must be a dictionary.")

        if len(row) > MAX_SQL_OUTPUT_COLUMNS:
            raise ValueError("SQL result row contains too many columns.")

    if row_count != len(rows):
        raise ValueError("SQL tool output row_count does not match rows.")

    normalized = validate_tool_output(result)

    if not isinstance(normalized, dict):
        raise TypeError("Normalized SQL tool output must be a dictionary.")

    return normalized
