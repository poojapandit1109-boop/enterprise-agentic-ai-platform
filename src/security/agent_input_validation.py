"""Reusable validation for untrusted agent inputs."""

import math
import re
from collections.abc import Mapping
from typing import Any

from src.security.prompt_injection import UnsafeInputError

MAX_AGENT_TEXT_LENGTH = 12_000
MAX_DATASET_ROWS = 1_000
MAX_DATASET_COLUMNS = 100
MAX_COLUMN_NAME_LENGTH = 256
MAX_ALLOWED_TABLES = 100
MAX_RECORD_VALUE_LENGTH = 12_000
MAX_DATASET_CELLS = 50_000
MAX_DATASET_TOTAL_STRING_LENGTH = 5_242_880

SQL_IDENTIFIER_PATTERN = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*"
    r"(?:\.[A-Za-z_][A-Za-z0-9_]*){0,2}$"
)


def validate_required_text(
    value: Any,
    field_name: str,
    max_length: int = MAX_AGENT_TEXT_LENGTH,
) -> str:
    """Validate and normalize a required text input."""

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} cannot be empty.")

    clean_value = value.strip()

    if len(clean_value) > max_length:
        raise UnsafeInputError(
            f"{field_name} exceeds the maximum allowed length "
            f"of {max_length}."
        )

    return clean_value


def validate_allowed_tables(
    allowed_tables: Any,
) -> set[str]:
    """Validate a bounded collection of SQL table identifiers."""

    if not isinstance(allowed_tables, (set, list, tuple)):
        raise TypeError(
            "Allowed tables must be a set, list, or tuple."
        )

    if not allowed_tables:
        raise ValueError("Allowed tables cannot be empty.")

    if len(allowed_tables) > MAX_ALLOWED_TABLES:
        raise ValueError(
            f"Allowed tables cannot exceed {MAX_ALLOWED_TABLES} entries."
        )

    validated_tables: set[str] = set()

    for table_name in allowed_tables:
        if not isinstance(table_name, str):
            raise TypeError("Every allowed table name must be a string.")

        clean_name = table_name.strip()

        if not clean_name:
            raise ValueError("Allowed table names cannot be empty.")

        if len(clean_name) > MAX_COLUMN_NAME_LENGTH:
            raise ValueError("Allowed table name is too long.")

        if not SQL_IDENTIFIER_PATTERN.fullmatch(clean_name):
            raise ValueError(
                f"Invalid SQL table identifier: {clean_name}."
            )

        validated_tables.add(clean_name)

    if not validated_tables:
        raise ValueError("Allowed tables cannot be empty.")

    return validated_tables


def validate_dataset_records(
    records: Any,
) -> list[dict[str, Any]]:
    """Validate dataset shape, size, columns, and scalar values."""

    if not isinstance(records, list) or not records:
        raise ValueError("Analysis dataset cannot be empty.")

    if len(records) > MAX_DATASET_ROWS:
        raise ValueError(
            f"Dataset cannot exceed {MAX_DATASET_ROWS} rows."
        )

    validated_records: list[dict[str, Any]] = []
    expected_columns: set[str] | None = None
    total_cells = 0
    total_string_length = 0

    for row_index, record in enumerate(records):
        if not isinstance(record, Mapping):
            raise TypeError(
                f"Dataset record {row_index} must be a dictionary."
            )

        if not record:
            raise ValueError(
                f"Dataset record {row_index} cannot be empty."
            )

        if len(record) > MAX_DATASET_COLUMNS:
            raise ValueError(
                f"Dataset record {row_index} exceeds "
                f"{MAX_DATASET_COLUMNS} columns."
            )

        total_cells += len(record)

        if total_cells > MAX_DATASET_CELLS:
            raise ValueError(
                f"Dataset cannot exceed {MAX_DATASET_CELLS} total cells."
            )

        clean_record: dict[str, Any] = {}

        for column_name, value in record.items():
            if not isinstance(column_name, str):
                raise TypeError("Dataset column names must be strings.")

            clean_name = column_name.strip()

            if not clean_name:
                raise ValueError("Dataset column names cannot be empty.")

            if len(clean_name) > MAX_COLUMN_NAME_LENGTH:
                raise ValueError("Dataset column name is too long.")

            if clean_name in clean_record:
                raise ValueError(
                    f"Duplicate dataset column name: {clean_name}."
                )

            if isinstance(value, str):
                if len(value) > MAX_RECORD_VALUE_LENGTH:
                    raise ValueError(
                        f"Value in column {clean_name} exceeds "
                        f"{MAX_RECORD_VALUE_LENGTH} characters."
                    )

                total_string_length += len(value)

                if total_string_length > MAX_DATASET_TOTAL_STRING_LENGTH:
                    raise ValueError(
                        "Dataset exceeds the maximum combined string "
                        f"length of {MAX_DATASET_TOTAL_STRING_LENGTH}."
                    )
            elif isinstance(value, float):
                if not math.isfinite(value):
                    raise ValueError(
                        f"Non-finite value in column {clean_name}."
                    )
            elif value is not None and not isinstance(
                value, (bool, int)
            ):
                raise TypeError(
                    f"Unsupported value type in column {clean_name}."
                )

            clean_record[clean_name] = value

        current_columns = set(clean_record)

        if expected_columns is None:
            expected_columns = current_columns
        elif current_columns != expected_columns:
            raise ValueError(
                "All dataset records must contain the same columns."
            )

        validated_records.append(clean_record)

    return validated_records
