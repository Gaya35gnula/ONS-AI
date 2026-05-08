from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, text

try:
    from models import workflow as _workflow  # noqa: F401
    from models.ai_employee import AIEmployee
    from models.artifact import Artifact
    from models.employee_delegation import EmployeeDelegation
    from models.task import Task
except ImportError:
    from backend.models import workflow as _workflow  # noqa: F401
    from backend.models.ai_employee import AIEmployee
    from backend.models.artifact import Artifact
    from backend.models.employee_delegation import EmployeeDelegation
    from backend.models.task import Task


MAX_DELEGATION_DEPTH = 5
DELEGATION_TIMEOUT_MINUTES = 30


def _task_depth(db: Any, task: Task) -> int:
    depth = 0
    current = task
    while current.parent_task_id is not None and depth < 100:
        depth += 1
        current = db.query(Task).filter(Task.id == current.parent_task_id).first()
        if current is None:
            break
    return depth


def _process_new_tasks(db: Any) -> int:
    """Legacy V1 orchestrator — tasks now run through agent_brain via task_runner."""
    return 0


def _process_waiting_parents(db: Any) -> int:
    """Legacy V1 orchestrator — delegations handled by agent_brain."""
    return 0


def _cleanup_stale_delegations(db: Any) -> int:
    stale_ids = db.execute(
        text(
            """
            SELECT id
            FROM employee_delegations
            WHERE status = 'accepted'
              AND created_at < NOW() - (:timeout_minutes || ' minutes')::interval
            ORDER BY created_at ASC
            """
        ),
        {"timeout_minutes": str(DELEGATION_TIMEOUT_MINUTES)},
    ).fetchall()

    stale = [
        db.query(EmployeeDelegation).filter(EmployeeDelegation.id == row[0]).first()
        for row in stale_ids
    ]
    stale = [item for item in stale if item is not None]

    cleaned = 0
    for delegation in stale:
        delegation.status = "failed"

        parent_task = None
        if delegation.parent_task_id is not None:
            parent_task = db.query(Task).filter(Task.id == delegation.parent_task_id).first()

        if parent_task is not None and parent_task.status != "completed":
            parent_task.status = "failed"

            db.add(
                Artifact(
                    workspace_id=parent_task.workspace_id,
                    task_id=parent_task.id,
                    employee_id=parent_task.employee_id,
                    artifact_type="delegation_timeout",
                    content={
                        "message": "Delegation timed out",
                        "delegation_id": str(delegation.id),
                        "timeout_minutes": DELEGATION_TIMEOUT_MINUTES,
                    },
                )
            )

            subtasks = (
                db.query(Task)
                .filter(
                    Task.parent_task_id == parent_task.id,
                    Task.status.in_(["pending", "planning", "running", "waiting_for_subtask"]),
                )
                .all()
            )
            for subtask in subtasks:
                subtask.status = "failed"

        cleaned += 1

    if cleaned:
        db.commit()

    return cleaned


def run_orchestrator_once(db: Any) -> dict[str, int]:
    started_at = datetime.utcnow()
    stale_delegations_failed = _cleanup_stale_delegations(db)
    processed_new = _process_new_tasks(db)
    resumed_parents = _process_waiting_parents(db)
    finished_at = datetime.utcnow()

    return {
        "stale_delegations_failed": stale_delegations_failed,
        "processed_new_tasks": processed_new,
        "resumed_parent_tasks": resumed_parents,
        "duration_ms": int((finished_at - started_at).total_seconds() * 1000),
    }


def get_orchestrator_health(db: Any) -> dict[str, int]:
    tasks_pending = db.query(func.count(Task.id)).filter(Task.status == "pending").scalar() or 0
    tasks_running = db.query(func.count(Task.id)).filter(Task.status == "running").scalar() or 0
    tasks_waiting_for_subtask = (
        db.query(func.count(Task.id)).filter(Task.status == "waiting_for_subtask").scalar() or 0
    )
    tasks_failed = db.query(func.count(Task.id)).filter(Task.status == "failed").scalar() or 0
    delegations_active = (
        db.query(func.count(EmployeeDelegation.id))
        .filter(EmployeeDelegation.status.in_(["pending", "accepted"]))
        .scalar()
        or 0
    )
    delegations_failed = (
        db.query(func.count(EmployeeDelegation.id))
        .filter(EmployeeDelegation.status == "failed")
        .scalar()
        or 0
    )
    employees_active = db.query(func.count(AIEmployee.id)).filter(AIEmployee.status == "active").scalar() or 0

    return {
        "tasks_pending": int(tasks_pending),
        "tasks_running": int(tasks_running),
        "tasks_waiting_for_subtask": int(tasks_waiting_for_subtask),
        "tasks_failed": int(tasks_failed),
        "delegations_active": int(delegations_active),
        "delegations_failed": int(delegations_failed),
        "employees_active": int(employees_active),
    }
