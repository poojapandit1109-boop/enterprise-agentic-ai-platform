"""Pydantic schemas for task API requests and responses."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TaskCreate(BaseModel):
    """Validate task creation requests."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=255)
    input_data: dict[str, Any] = Field(default_factory=dict)

    @field_validator("title", mode="before")
    @classmethod
    def strip_title_whitespace(cls, value: Any) -> Any:
        """Remove surrounding whitespace before title validation."""

        if isinstance(value, str):
            return value.strip()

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
