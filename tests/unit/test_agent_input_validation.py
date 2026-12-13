import pytest

from src.security.agent_input_validation import (
    MAX_ALLOWED_TABLES,
    MAX_DATASET_CELLS,
    MAX_DATASET_ROWS,
    MAX_DATASET_TOTAL_STRING_LENGTH,
    validate_allowed_tables,
    validate_dataset_records,
    validate_required_text,
)
from src.security.prompt_injection import UnsafeInputError


def test_validate_required_text_strips_whitespace():
    assert validate_required_text("  Analyze churn  ", "Objective") == (
        "Analyze churn"
    )


def test_validate_required_text_rejects_empty_input():
    with pytest.raises(ValueError, match="cannot be empty"):
        validate_required_text("  ", "Objective")


def test_validate_required_text_rejects_non_string():
    with pytest.raises(ValueError, match="cannot be empty"):
        validate_required_text(123, "Objective")


def test_validate_required_text_rejects_oversized_input():
    with pytest.raises(UnsafeInputError, match="maximum allowed length"):
        validate_required_text("A" * 12_001, "Objective")


def test_validate_allowed_tables_returns_clean_set():
    result = validate_allowed_tables([" customers ", "orders"])

    assert result == {"customers", "orders"}


def test_validate_allowed_tables_rejects_invalid_container():
    with pytest.raises(TypeError, match="set, list, or tuple"):
        validate_allowed_tables("customers")


def test_validate_allowed_tables_rejects_empty_collection():
    with pytest.raises(ValueError, match="cannot be empty"):
        validate_allowed_tables([])


def test_validate_allowed_tables_rejects_invalid_identifier():
    with pytest.raises(ValueError, match="Invalid SQL table identifier"):
        validate_allowed_tables(["customers; DROP TABLE users"])


def test_validate_allowed_tables_rejects_too_many_tables():
    tables = [f"table_{index}" for index in range(MAX_ALLOWED_TABLES + 1)]

    with pytest.raises(ValueError, match="cannot exceed"):
        validate_allowed_tables(tables)


def test_validate_dataset_records_accepts_valid_records():
    records = [
        {"customer_id": 1, "spend": 100.0},
        {"customer_id": 2, "spend": 200.0},
    ]

    result = validate_dataset_records(records)

    assert result == records
    assert result is not records


def test_validate_dataset_records_rejects_empty_dataset():
    with pytest.raises(ValueError, match="cannot be empty"):
        validate_dataset_records([])


def test_validate_dataset_records_rejects_non_dictionary_record():
    with pytest.raises(TypeError, match="must be a dictionary"):
        validate_dataset_records([{"spend": 100}, "invalid"])


def test_validate_dataset_records_rejects_inconsistent_columns():
    records = [
        {"customer_id": 1, "spend": 100},
        {"customer_id": 2, "revenue": 200},
    ]

    with pytest.raises(ValueError, match="same columns"):
        validate_dataset_records(records)


def test_validate_dataset_records_rejects_unsupported_values():
    with pytest.raises(TypeError, match="Unsupported value type"):
        validate_dataset_records([{"metadata": {"source": "test"}}])


def test_validate_dataset_records_rejects_non_finite_values():
    with pytest.raises(ValueError, match="Non-finite value"):
        validate_dataset_records([{"spend": float("nan")}])

    with pytest.raises(ValueError, match="Non-finite value"):
        validate_dataset_records([{"spend": float("inf")}])


def test_validate_dataset_records_rejects_too_many_rows():
    records = [{"customer_id": index} for index in range(MAX_DATASET_ROWS + 1)]

    with pytest.raises(ValueError, match="cannot exceed"):
        validate_dataset_records(records)


def test_validate_dataset_records_rejects_oversized_string():
    with pytest.raises(ValueError, match="characters"):
        validate_dataset_records([{"description": "A" * 12_001}])
def test_validate_allowed_tables_accepts_schema_qualified_names():
    result = validate_allowed_tables(
        ["customers", "public.orders", "warehouse.analytics.events"]
    )

    assert result == {
        "customers",
        "public.orders",
        "warehouse.analytics.events",
    }


def test_validate_dataset_records_rejects_too_many_total_cells():
    records = [
        {f"column_{column}": column for column in range(100)}
        for _ in range(501)
    ]

    assert len(records) * 100 > MAX_DATASET_CELLS

    with pytest.raises(ValueError, match="total cells"):
        validate_dataset_records(records)


def test_validate_dataset_records_rejects_excessive_total_string_length():
    value_length = 12_000
    number_of_values = (MAX_DATASET_TOTAL_STRING_LENGTH // value_length) + 1

    records = [
        {"description": "A" * value_length}
        for _ in range(number_of_values)
    ]

    with pytest.raises(ValueError, match="combined string length"):
        validate_dataset_records(records)
