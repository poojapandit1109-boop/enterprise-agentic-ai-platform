"""Reusable validation for untrusted tool arguments."""

import math
import re
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any
from uuid import UUID

MAX_TOOL_PARAMETERS = 100
MAX_TOOL_PARAMETER_NAME_LENGTH = 128
MAX_TOOL_PARAMETER_VALUE_LENGTH = 12_000
MAX_TOOL_PARAMETER_TOTAL_SIZE = 1_048_576
MAX_TOOL_INTEGER_BITS = 4_096

PARAMETER_NAME_PATTERN = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*$"
)

SUPPORTED_PARAMETER_TYPES = (
    str,
    bytes,
    bool,
    int,
    float,
    Decimal,
    date,
    datetime,
    time,
    UUID,
)


def validate_sql_parameters(
    parameters: Any,
) -> dict[str, Any]:
    """Validate and return bounded scalar SQL parameters."""

    if not isinstance(parameters, dict):
        raise TypeError("SQL parameters must be a dictionary.")

    if len(parameters) > MAX_TOOL_PARAMETERS:
        raise ValueError(
            f"SQL parameters cannot exceed {MAX_TOOL_PARAMETERS} entries."
        )

    validated: dict[str, Any] = {}
    total_size = 0

    for name, value in parameters.items():
        if not isinstance(name, str):
            raise TypeError("SQL parameter names must be strings.")

        if (
            not name
            or len(name) > MAX_TOOL_PARAMETER_NAME_LENGTH
            or not PARAMETER_NAME_PATTERN.fullmatch(name)
        ):
            raise ValueError("SQL parameter name is invalid.")

        if value is None:
            validated[name] = value
            continue

        if isinstance(value, bool):
            validated[name] = value
            continue

        if isinstance(value, int):
            if value.bit_length() > MAX_TOOL_INTEGER_BITS:
                raise ValueError("SQL integer parameter is too large.")

            validated[name] = value
            continue

        if isinstance(value, float):
            if not math.isfinite(value):
                raise ValueError(
                    "SQL float parameters must be finite."
                )

            validated[name] = value
            continue

        if isinstance(value, Decimal):
            if not value.is_finite():
                raise ValueError(
                    "SQL decimal parameters must be finite."
                )

            validated[name] = value
            continue

        if isinstance(value, (str, bytes)):
            value_size = len(value)

            if value_size > MAX_TOOL_PARAMETER_VALUE_LENGTH:
                raise ValueError(
                    "SQL parameter value exceeds the maximum length."
                )

            total_size += value_size

            if total_size > MAX_TOOL_PARAMETER_TOTAL_SIZE:
                raise ValueError(
                    "Combined SQL parameter values exceed the size limit."
                )

            validated[name] = value
            continue

        if isinstance(value, SUPPORTED_PARAMETER_TYPES):
            validated[name] = value
            continue

        raise TypeError(
            f"Unsupported SQL parameter type for '{name}': "
            f"{type(value).__name__}."
        )

    return validated
