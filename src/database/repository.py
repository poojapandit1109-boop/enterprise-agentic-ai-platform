
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.database.models import AgentExecution, Task


def create_task(
    db: Session,
    title: str,
    input_data: dict,
) -> Task:
    """Create and persist a new task."""

    task = Task(
        title=title,
        input_data=input_data,
        status="pending",
    )

    try:
        db.add(task)
        db.commit()
        db.refresh(task)
        return task
    except Exception:
        db.rollback()
        raise


def get_task(db: Session, task_id: UUID) -> Task | None:
    """Retrieve a task by its UUID."""

    statement = select(Task).where(Task.id == task_id)
    return db.execute(statement).scalar_one_or_none()


def update_task_status(
    db: Session,
    task_id: UUID,
    status: str,
) -> Task | None:
    """Update the status of an existing task."""

    task = get_task(db, task_id)

    if task is None:
        return None

    try:
        task.status = status
        db.commit()
        db.refresh(task)
        return task
    except Exception:
        db.rollback()
        raise


def create_agent_execution(
    db: Session,
    task_id: UUID,
    agent_name: str,
    output: str | None = None,
    metadata_json: dict | None = None,
) -> AgentExecution:
    """Save an agent execution result."""

    execution = AgentExecution(
        task_id=task_id,
        agent_name=agent_name,
        status="completed",
        output=output,
        metadata_json=metadata_json or {},
    )

    try:
        db.add(execution)
        db.commit()
        db.refresh(execution)
        return execution
    except Exception:
        db.rollback()
        raise


def get_agent_executions(
    db: Session,
    task_id: UUID,
) -> list[AgentExecution]:
    """Retrieve all executions belonging to a task."""

    statement = (
        select(AgentExecution)
        .where(AgentExecution.task_id == task_id)
        .order_by(AgentExecution.created_at)
    )

    return list(db.execute(statement).scalars().all())


def list_agent_executions(
    db: Session,
    task_id: UUID,
    skip: int = 0,
    limit: int = 20,
    status: str | None = None,
) -> tuple[list[AgentExecution], int]:
    """Retrieve paginated executions with an optional status filter."""

    statement = select(AgentExecution).where(
        AgentExecution.task_id == task_id
    )
    count_statement = (
        select(func.count())
        .select_from(AgentExecution)
        .where(AgentExecution.task_id == task_id)
    )

    if status is not None:
        statement = statement.where(
            AgentExecution.status == status
        )
        count_statement = count_statement.where(
            AgentExecution.status == status
        )

    total = db.execute(count_statement).scalar_one()

    statement = (
        statement
        .order_by(
            AgentExecution.created_at.desc(),
            AgentExecution.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    executions = list(
        db.execute(statement).scalars().all()
    )

    return executions, total




def get_agent_execution_summary(
    db: Session,
    task_id: UUID,
) -> dict[str, int]:
    """Count agent executions grouped by status for one task."""

    statement = (
        select(
            AgentExecution.status,
            func.count().label("total"),
        )
        .where(AgentExecution.task_id == task_id)
        .group_by(AgentExecution.status)
    )

    rows = db.execute(statement).all()

    return {
        status: count
        for status, count in rows
    }

def get_agent_execution(
    db: Session,
    task_id: UUID,
    execution_id: UUID,
) -> AgentExecution | None:
    """Retrieve one execution belonging to a specific task."""

    statement = select(AgentExecution).where(
        AgentExecution.task_id == task_id,
        AgentExecution.id == execution_id,
    )

    return db.execute(statement).scalar_one_or_none()


def delete_task(db: Session, task_id: UUID) -> bool:
    """Delete a task and its associated executions."""

    task = get_task(db, task_id)

    if task is None:
        return False

    try:
        db.delete(task)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


def list_tasks(
    db: Session,
    skip: int = 0,
    limit: int = 20,
    status: str | None = None,
) -> tuple[list[Task], int]:
    """Retrieve paginated tasks with an optional status filter."""

    statement = select(Task)
    count_statement = select(func.count()).select_from(Task)

    if status is not None:
        statement = statement.where(Task.status == status)
        count_statement = count_statement.where(Task.status == status)

    total = db.execute(count_statement).scalar_one()

    statement = (
        statement
        .order_by(Task.created_at.desc(), Task.id.desc())
        .offset(skip)
        .limit(limit)
    )

    tasks = list(db.execute(statement).scalars().all())

    return tasks, total

