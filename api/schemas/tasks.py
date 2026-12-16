"""Pydantic schemas for task API requests and responses."""

import math
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_INPUT_DEPTH = 8
MAX_COLLECTION_ITEMS = 100
MAX_STRING_LENGTH = 12_000
MAX_INPUT_VALUES = 1_000
MAX_KEY_LENGTH = 256


def _validate_input_value(
    value: Any,
    depth: int,
    counter: list[int],
) -> None:
    """Validate nested input values and enforce resource limits."""

    counter[0] += 1

    if counter[0] > MAX_INPUT_VALUES:
        raise ValueError("Input data contains too many values.")

    if depth > MAX_INPUT_DEPTH:
        raise ValueError("Input data exceeds the maximum nesting depth.")

    if isinstance(value, dict):
        if len(value) > MAX_COLLECTION_ITEMS:
            raise ValueError("Input dictionary contains too many items.")

        for key, nested_value in value.items():
            if not isinstance(key, str):
                raise TypeError("Input dictionary keys must be strings.")

            if len(key) > MAX_KEY_LENGTH:
                raise ValueError("Input dictionary key is too long.")

            _validate_input_value(
                nested_value,
                depth + 1,
                counter,
            )

    elif isinstance(value, list):
        if len(value) > MAX_COLLECTION_ITEMS:
            raise ValueError("Input list contains too many items.")

        for nested_value in value:
            _validate_input_value(
                nested_value,
                depth + 1,
                counter,
            )

    elif isinstance(value, str):
        if len(value) > MAX_STRING_LENGTH:
            raise ValueError("Input string exceeds the maximum length.")

    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Input numbers must be finite.")

    elif value is None or isinstance(value, (bool, int)):
        return

    else:
        raise ValueError("Input data contains an unsupported value type.")


class TaskCreate(BaseModel):
    """Validate task creation requests."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=255)
    input_data: dict[str, Any] = Field(
        default_factory=dict,
        max_length=MAX_COLLECTION_ITEMS,
    )

    @field_validator("title", mode="before")
    @classmethod
    def strip_title_whitespace(cls, value: Any) -> Any:
        """Remove surrounding whitespace before title validation."""

        if isinstance(value, str):
            return value.strip()

        return value

    @field_validator("input_data")
    @classmethod
    def validate_input_data(
        cls,
        value: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate nested task input and enforce resource limits."""

        counter = [0]

        _validate_input_value(
            value,
            depth=0,
            counter=counter,
        )

        return value


class TaskStatusUpdate(BaseModel):
    """Validate task status update requests."""

    model_config = ConfigDict(extra="forbid")

    status: Literal[
        "pending",
        "running",
        "completed",
        "failed",
    ]


class TaskResponse(BaseModel):
    """Serialize task records."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    status: str
    input_data: dict[str, Any]
    created_at: datetime


class AgentExecutionResponse(BaseModel):
    """Serialize agent execution records."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID
    agent_name: str
    status: str
    output: str | None
    metadata_json: dict[str, Any]
    created_at: datetime


class AgentExecutionListResponse(BaseModel):
    """Serialize paginated agent execution responses."""

    items: list[AgentExecutionResponse]
    total: int = Field(ge=0)
    skip: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)


class TaskListResponse(BaseModel):
    """Serialize paginated task listing responses."""

    items: list[TaskResponse]
    total: int = Field(ge=0)
    skip: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)

class AgentExecutionSummaryResponse(BaseModel):
    """Serialize aggregated execution counts for a task."""

    task_id: UUID
    total: int = Field(ge=0)
    completed: int = Field(ge=0)
    failed: int = Field(ge=0)
    running: int = Field(ge=0)
    pending: int = Field(ge=0)

