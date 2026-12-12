import pytest
from pydantic import ValidationError

from api.schemas.tasks import TaskCreate


def test_accepts_valid_nested_input():
    payload = TaskCreate(
        title="Analyze customer churn",
        input_data={
            "customer": {
                "spend": 250,
                "active": True,
                "tags": ["premium", "returning"],
            }
        },
    )

    assert payload.input_data["customer"]["spend"] == 250


def test_accepts_empty_input_data():
    payload = TaskCreate(title="Analyze customer churn")

    assert payload.input_data == {}


def test_rejects_too_many_top_level_fields():
    data = {f"field_{index}": index for index in range(101)}

    with pytest.raises(ValidationError):
        TaskCreate(title="Analyze customer churn", input_data=data)


def test_rejects_too_many_nested_dictionary_items():
    data = {"items": {f"field_{index}": index for index in range(101)}}

    with pytest.raises(ValidationError, match="too many items"):
        TaskCreate(title="Analyze customer churn", input_data=data)


def test_rejects_too_many_list_items():
    data = {"items": list(range(101))}

    with pytest.raises(ValidationError, match="too many items"):
        TaskCreate(title="Analyze customer churn", input_data=data)


def test_rejects_excessive_nesting():
    value = "deep value"

    for _ in range(8):
        value = {"nested": value}

    with pytest.raises(ValidationError, match="nesting depth"):
        TaskCreate(
            title="Analyze customer churn",
            input_data={"payload": value},
        )


def test_accepts_string_at_maximum_length():
    payload = TaskCreate(
        title="Analyze customer churn",
        input_data={"description": "x" * 12_000},
    )

    assert len(payload.input_data["description"]) == 12_000


def test_rejects_string_above_maximum_length():
    with pytest.raises(ValidationError, match="maximum length"):
        TaskCreate(
            title="Analyze customer churn",
            input_data={"description": "x" * 12_001},
        )


def test_rejects_dictionary_key_above_maximum_length():
    data = {"x" * 257: "value"}

    with pytest.raises(ValidationError, match="key is too long"):
        TaskCreate(title="Analyze customer churn", input_data=data)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_rejects_non_finite_numbers(value):
    with pytest.raises(ValidationError, match="must be finite"):
        TaskCreate(
            title="Analyze customer churn",
            input_data={"value": value},
        )


def test_rejects_non_string_dictionary_keys():
    with pytest.raises(ValidationError):
        TaskCreate(
            title="Analyze customer churn",
            input_data={123: "invalid key"},
        )


def test_rejects_unsupported_python_values():
    with pytest.raises(ValidationError, match="unsupported value type"):
        TaskCreate(
            title="Analyze customer churn",
            input_data={"value": ("unexpected", "tuple")},
        )


def test_rejects_more_than_maximum_total_values():
    data = {f"field_{index}": list(range(10)) for index in range(100)}

    with pytest.raises(ValidationError, match="too many values"):
        TaskCreate(title="Analyze customer churn", input_data=data)
