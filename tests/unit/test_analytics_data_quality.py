import pandas as pd
import pytest

from src.analytics import DataQualityError, profile_dataset


def test_profiles_basic_dataset():
    records = [
        {"spend": 100, "churned": 0},
        {"spend": 200, "churned": 1},
        {"spend": 100, "churned": 0},
    ]

    result = profile_dataset(records)

    assert result["row_count"] == 3
    assert result["column_count"] == 2
    assert result["total_cells"] == 6
    assert result["missing_values"] == 0
    assert result["duplicate_rows"] == 1
    assert result["duplicate_percentage"] == pytest.approx(33.33)
    assert result["numeric_columns"] == ["spend", "churned"]


def test_profiles_missing_values():
    records = [
        {"name": "A", "spend": 100},
        {"name": "B", "spend": None},
        {"name": None, "spend": 300},
    ]

    result = profile_dataset(records)

    assert result["missing_values"] == 2
    assert result["missing_percentage"] == pytest.approx(33.33)
    assert result["column_profiles"]["name"]["missing_values"] == 1
    assert result["column_profiles"]["spend"]["missing_values"] == 1


def test_profiles_column_completeness():
    records = [
        {"customer": "A", "spend": 100},
        {"customer": "B", "spend": None},
        {"customer": "C", "spend": 300},
        {"customer": None, "spend": 400},
    ]

    result = profile_dataset(records)

    assert (
        result["column_profiles"]["customer"]["completeness_percentage"]
        == 75.0
    )
    assert (
        result["column_profiles"]["spend"]["completeness_percentage"]
        == 75.0
    )


def test_identifies_numeric_and_categorical_columns():
    records = [
        {"spend": 100, "segment": "premium", "active": True},
        {"spend": 200, "segment": "standard", "active": False},
    ]

    result = profile_dataset(records)

    assert result["numeric_columns"] == ["spend"]
    assert result["categorical_columns"] == ["segment", "active"]


def test_profiles_pandas_dataframe():
    dataframe = pd.DataFrame(
        [
            {"spend": 100},
            {"spend": 200},
        ]
    )

    result = profile_dataset(dataframe)

    assert result["row_count"] == 2
    assert result["column_profiles"]["spend"]["unique_values"] == 2


def test_rejects_empty_records():
    with pytest.raises(DataQualityError, match="empty"):
        profile_dataset([])


def test_rejects_invalid_record_items():
    with pytest.raises(DataQualityError, match="dictionary"):
        profile_dataset([{"spend": 100}, "invalid"])


def test_rejects_empty_dataframe():
    with pytest.raises(DataQualityError, match="empty"):
        profile_dataset(pd.DataFrame())


def test_rejects_duplicate_dataframe_columns():
    dataframe = pd.DataFrame(
        [[100, 200]],
        columns=["spend", "spend"],
    )

    with pytest.raises(DataQualityError, match="unique"):
        profile_dataset(dataframe)
