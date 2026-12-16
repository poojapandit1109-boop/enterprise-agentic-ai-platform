
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from api.schemas.tasks import (
    AgentExecutionListResponse,
    AgentExecutionResponse,
    AgentExecutionSummaryResponse,
    TaskCreate,
    TaskListResponse,
    TaskResponse,
    TaskStatusUpdate,
)
from src.database.connection import get_db
from src.database.repository import (
    create_task,
    delete_task,
    get_agent_execution,
    get_agent_execution_summary,
    get_task,
    list_agent_executions,
    list_tasks,
    update_task_status,
)

router = APIRouter(
    prefix="/api/v1/tasks",
    tags=["Tasks"],
)


@router.get(
    "",
    response_model=TaskListResponse,
)
def retrieve_tasks(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    status_filter: Literal[
        "pending",
        "running",
        "completed",
        "failed",
    ] | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    """Retrieve paginated tasks with an optional status filter."""

    tasks, total = list_tasks(
        db=db,
        skip=skip,
        limit=limit,
        status=status_filter,
    )

    return {
        "items": tasks,
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_task(
    payload: TaskCreate,
    db: Session = Depends(get_db),
):
    """Create a new task."""

    return create_task(
        db=db,
        title=payload.title,
        input_data=payload.input_data,
    )


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
)
def retrieve_task(
    task_id: UUID,
    db: Session = Depends(get_db),
):
    """Retrieve a task by ID."""

    task = get_task(db, task_id)

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found",
        )

    return task


@router.patch(
    "/{task_id}/status",
    response_model=TaskResponse,
)
def change_task_status(
    task_id: UUID,
    payload: TaskStatusUpdate,
    db: Session = Depends(get_db),
):
    """Update task status."""

    task = update_task_status(
        db=db,
        task_id=task_id,
        status=payload.status,
    )

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found",
        )

    return task


@router.get(
    "/{task_id}/executions",
    response_model=AgentExecutionListResponse,
)
def retrieve_task_executions(
    task_id: UUID,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    status_filter: Literal[
        "pending",
        "running",
        "completed",
        "failed",
    ] | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    """Retrieve paginated agent executions for a task."""

    task = get_task(db, task_id)

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found",
        )

    executions, total = list_agent_executions(
        db=db,
        task_id=task_id,
        skip=skip,
        limit=limit,
        status=status_filter,
    )

    return {
        "items": executions,
        "total": total,
        "skip": skip,
        "limit": limit,
    }




@router.get(
    "/{task_id}/executions/summary",
    response_model=AgentExecutionSummaryResponse,
)
def retrieve_task_execution_summary(
    task_id: UUID,
    db: Session = Depends(get_db),
):
    """Retrieve aggregated execution counts for a task."""

    task = get_task(db, task_id)

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found",
        )

    counts = get_agent_execution_summary(
        db=db,
        task_id=task_id,
    )

    return {
        "task_id": task_id,
        "total": sum(counts.values()),
        "completed": counts.get("completed", 0),
        "failed": counts.get("failed", 0),
        "running": counts.get("running", 0),
        "pending": counts.get("pending", 0),
    }


@router.get(
    "/{task_id}/executions/{execution_id}",
    response_model=AgentExecutionResponse,
)
def retrieve_agent_execution(
    task_id: UUID,
    execution_id: UUID,
    db: Session = Depends(get_db),
):
    """Retrieve one execution belonging to a specific task."""

    execution = get_agent_execution(
        db=db,
        task_id=task_id,
        execution_id=execution_id,
    )

    if execution is None:
        raise HTTPException(
            status_code=404,
            detail="Execution not found",
        )

    return execution



@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_task(
    task_id: UUID,
    db: Session = Depends(get_db),
):
    """Delete a task and associated executions."""

    deleted = delete_task(db, task_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Task not found",
        )

    return Response(status_code=204)
