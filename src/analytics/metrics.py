"""Deterministic customer and business analytics metrics."""

from __future__ import annotations

import math
from typing import Any


class BusinessMetricsError(ValueError):
    """Raised when business metrics cannot be calculated."""


def calculate_customer_metrics(
    records: list[dict[str, Any]],
    churn_column: str = "churned",
    spend_column: str | None = "monthly_spend",
) -> dict[str, Any]:
    """Calculate customer churn, retention, and optional spend metrics."""

    if not isinstance(records, list) or not records:
        raise BusinessMetricsError("Customer dataset cannot be empty.")

    if not all(isinstance(record, dict) for record in records):
        raise BusinessMetricsError(
            "Every customer record must be a dictionary."
        )

    if not isinstance(churn_column, str) or not churn_column.strip():
        raise BusinessMetricsError("Churn column name must be valid.")

    if spend_column is not None and (
        not isinstance(spend_column, str) or not spend_column.strip()
    ):
        raise BusinessMetricsError("Spend column name must be valid.")

    customer_count = len(records)
    churned_count = 0
    spend_values: list[float] = []

    for index, record in enumerate(records):
        if churn_column not in record:
            raise BusinessMetricsError(
                f"Customer record {index} is missing '{churn_column}'."
            )

        churn_value = record[churn_column]

        if isinstance(churn_value, bool):
            is_churned = churn_value
        elif isinstance(churn_value, (int, float)) and churn_value in (0, 1):
            is_churned = bool(churn_value)
        else:
            raise BusinessMetricsError(
                f"Customer record {index} has an invalid churn indicator."
            )

        if is_churned:
            churned_count += 1

        if spend_column is not None:
            if spend_column not in record:
                raise BusinessMetricsError(
                    f"Customer record {index} is missing '{spend_column}'."
                )

            spend = record[spend_column]

            if (
                not isinstance(spend, (int, float))
                or isinstance(spend, bool)
                or not math.isfinite(spend)
                or spend < 0
            ):
                raise BusinessMetricsError(
                    f"Customer record {index} has invalid spending data."
                )

            spend_values.append(float(spend))

    retained_count = customer_count - churned_count

    result: dict[str, Any] = {
        "customer_count": customer_count,
        "churned_customers": churned_count,
        "retained_customers": retained_count,
        "churn_rate": round(churned_count / customer_count, 4),
        "retention_rate": round(retained_count / customer_count, 4),
    }

    if spend_column is not None:
        result["average_customer_spend"] = round(
            sum(spend_values) / len(spend_values),
            4,
        )

    return result
