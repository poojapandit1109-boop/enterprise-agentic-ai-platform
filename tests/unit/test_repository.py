
"""PostgreSQL integration tests for the task repository."""

import os
from uuid import uuid4

import pytest

from src.database.connection import SessionLocal
from src.database.repository import (
    create_agent_execution,
    create_task,
    delete_task,
    get_agent_execution,
    get_agent_execution_summary,
    get_agent_executions,
    get_task,
    list_agent_executions,
    list_tasks,
    update_task_status,
)

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_INTEGRATION") != "1",
    reason=(
        "PostgreSQL integration tests are disabled. "
        "Set RUN_DB_INTEGRATION=1 when PostgreSQL is available."
    ),
)


@pytest.fixture
def db():
    """Provide a real PostgreSQL session for integration testing."""

    session = SessionLocal()

    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def task(db):
    """Create a temporary task and clean it up after testing."""

    new_task = create_task(
        db=db,
        title="Automated repository test",
        input_data={"source": "pytest"},
    )

    yield new_task

    delete_task(db, new_task.id)


def test_create_and_retrieve_task(db, task):
    retrieved = get_task(db, task.id)

    assert retrieved is not None
    assert retrieved.id == task.id
    assert retrieved.title == "Automated repository test"
    assert retrieved.status == "pending"


def test_update_task_status(db, task):
    updated = update_task_status(
        db=db,
        task_id=task.id,
        status="completed",
    )

    assert updated is not None
    assert updated.status == "completed"


def test_create_and_retrieve_agent_execution(db, task):
    create_agent_execution(
        db=db,
        task_id=task.id,
        agent_name="ResearchAgent",
        output="Research completed successfully.",
        metadata_json={"source": "pytest"},
    )

    executions = get_agent_executions(db, task.id)

    assert len(executions) == 1
    assert executions[0].agent_name == "ResearchAgent"
    assert executions[0].status == "completed"


def test_delete_task_cascades_to_executions(db, task):
    create_agent_execution(
        db=db,
        task_id=task.id,
        agent_name="ResearchAgent",
        output="Temporary result",
    )

    task_id = task.id

    assert delete_task(db, task_id) is True
    assert get_task(db, task_id) is None
    assert get_agent_executions(db, task_id) == []


def test_get_nonexistent_task(db):
    result = get_task(db, uuid4())

    assert result is None


def test_update_nonexistent_task(db):
    result = update_task_status(
        db=db,
        task_id=uuid4(),
        status="completed",
    )

    assert result is None


def test_list_tasks_returns_paginated_results(db):
    created_tasks = [
        create_task(
            db=db,
            title=f"Pagination test task {index}",
            input_data={"index": index},
        )
        for index in range(3)
    ]

    try:
        tasks, total = list_tasks(db=db, skip=0, limit=2)

        assert len(tasks) == 2
        assert total >= 3
        assert all(task.id in {item.id for item in created_tasks} for task in tasks)

        next_page, next_total = list_tasks(db=db, skip=2, limit=2)

        assert next_total == total
        assert len(next_page) >= 1
        assert not {task.id for task in tasks}.intersection(
            {task.id for task in next_page}
        )
    finally:
        for task in created_tasks:
            delete_task(db, task.id)


def test_list_tasks_filters_by_status(db):
    pending_task = create_task(
        db=db,
        title="Pending pagination filter test",
        input_data={},
    )
    completed_task = create_task(
        db=db,
        title="Completed pagination filter test",
        input_data={},
    )

    try:
        update_task_status(
            db=db,
            task_id=completed_task.id,
            status="completed",
        )

        tasks, total = list_tasks(
            db=db,
            skip=0,
            limit=100,
            status="completed",
        )

        assert total >= 1
        assert all(task.status == "completed" for task in tasks)
        assert completed_task.id in {task.id for task in tasks}
        assert pending_task.id not in {task.id for task in tasks}
    finally:
        delete_task(db, pending_task.id)
        delete_task(db, completed_task.id)




def test_list_agent_executions_returns_paginated_results(db, task):
    """Retrieve execution records in separate pages."""

    created_executions = [
        create_agent_execution(
            db=db,
            task_id=task.id,
            agent_name=f"PaginationAgent{index}",
            output=f"Execution {index}",
        )
        for index in range(3)
    ]

    try:
        executions, total = list_agent_executions(
            db=db,
            task_id=task.id,
            skip=0,
            limit=2,
        )

        assert len(executions) == 2
        assert total == 3

        next_page, next_total = list_agent_executions(
            db=db,
            task_id=task.id,
            skip=2,
            limit=2,
        )

        assert next_total == 3
        assert len(next_page) == 1

        assert not {
            execution.id for execution in executions
        }.intersection({
            execution.id for execution in next_page
        })

    finally:
        for execution in created_executions:
            db.delete(execution)
        db.commit()


def test_list_agent_executions_returns_empty_for_task_without_executions(
    db,
    task,
):
    """Return an empty page when a task has no executions."""

    executions, total = list_agent_executions(
        db=db,
        task_id=task.id,
        skip=0,
        limit=20,
    )

    assert executions == []
    assert total == 0


def test_get_agent_execution_returns_matching_execution(db, task):
    """Retrieve an execution using both task and execution IDs."""

    execution = create_agent_execution(
        db=db,
        task_id=task.id,
        agent_name="ResearchAgent",
        output="Research completed",
        metadata_json={"source": "pytest"},
    )

    retrieved = get_agent_execution(
        db=db,
        task_id=task.id,
        execution_id=execution.id,
    )

    assert retrieved is not None
    assert retrieved.id == execution.id
    assert retrieved.task_id == task.id
    assert retrieved.agent_name == "ResearchAgent"
    assert retrieved.output == "Research completed"


def test_get_agent_execution_returns_none_for_wrong_task(db, task):
    """Do not return an execution when its task ID does not match."""

    execution = create_agent_execution(
        db=db,
        task_id=task.id,
        agent_name="ResearchAgent",
        output="Research completed",
    )

    retrieved = get_agent_execution(
        db=db,
        task_id=uuid4(),
        execution_id=execution.id,
    )

    assert retrieved is None


def test_get_agent_execution_returns_none_for_unknown_execution(db, task):
    """Return None when the execution UUID does not exist."""

    retrieved = get_agent_execution(
        db=db,
        task_id=task.id,
        execution_id=uuid4(),
    )

    assert retrieved is None

def test_get_agent_execution_summary_groups_status_counts(db, task):
    """Count executions by status for the requested task."""

    completed_execution = create_agent_execution(
        db=db,
        task_id=task.id,
        agent_name="ResearchAgent",
        output="Research completed",
    )

    failed_execution = create_agent_execution(
        db=db,
        task_id=task.id,
        agent_name="SQLAnalystAgent",
        output="SQL failed",
    )

    failed_execution.status = "failed"
    db.commit()

    summary = get_agent_execution_summary(
        db=db,
        task_id=task.id,
    )

    assert summary == {
        "completed": 1,
        "failed": 1,
    }
    assert completed_execution.task_id == task.id

