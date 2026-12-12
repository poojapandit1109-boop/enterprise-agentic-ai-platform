"""Reusable data-quality profiling utilities."""

from __future__ import annotations

from typing import Any

import pandas as pd


class DataQualityError(ValueError):
    """Raised when a dataset cannot be profiled."""


def profile_dataset(
    records: list[dict[str, Any]] | pd.DataFrame,
) -> dict[str, Any]:
    """Generate a reusable data-quality profile for a dataset."""

    if isinstance(records, pd.DataFrame):
        dataframe = records.copy()
    else:
        if not isinstance(records, list) or not records:
            raise DataQualityError("Dataset cannot be empty.")

        if not all(isinstance(record, dict) for record in records):
            raise DataQualityError(
                "Every dataset record must be a dictionary."
            )

        dataframe = pd.DataFrame.from_records(records)

    if dataframe.empty:
        raise DataQualityError("Dataset cannot be empty.")

    if not dataframe.columns.is_unique:
        raise DataQualityError("Dataset columns must be unique.")

    row_count = len(dataframe)
    column_count = len(dataframe.columns)

    missing_by_column = dataframe.isna().sum()
    missing_values = int(missing_by_column.sum())
    total_cells = row_count * column_count

    duplicate_rows = int(dataframe.duplicated().sum())

    column_profiles: dict[str, dict[str, Any]] = {}

    for column in dataframe.columns:
        series = dataframe[column]
        missing_count = int(series.isna().sum())
        non_missing_count = int(series.notna().sum())

        column_profiles[str(column)] = {
            "dtype": str(series.dtype),
            "missing_values": missing_count,
            "missing_percentage": round(
                missing_count / row_count * 100,
                2,
            ),
            "unique_values": int(series.nunique(dropna=True)),
            "completeness_percentage": round(
                non_missing_count / row_count * 100,
                2,
            ),
        }

    numeric_columns = [
        str(column)
        for column in dataframe.select_dtypes(include="number").columns
        if not pd.api.types.is_bool_dtype(dataframe[column])
    ]

    categorical_columns = [
        str(column)
        for column in dataframe.select_dtypes(
            include=["object", "category", "string", "bool"]
        ).columns
    ]

    return {
        "row_count": row_count,
        "column_count": column_count,
        "total_cells": total_cells,
        "missing_values": missing_values,
        "missing_percentage": round(
            missing_values / total_cells * 100,
            2,
        ),
        "duplicate_rows": duplicate_rows,
        "duplicate_percentage": round(
            duplicate_rows / row_count * 100,
            2,
        ),
        "numeric_columns": numeric_columns,
        "categorical_columns": categorical_columns,
        "column_profiles": column_profiles,
    }
