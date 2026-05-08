from __future__ import annotations

import logging
import os
import threading
import time
from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database import SessionLocal
from backend.models.agent_task import AgentTask
from backend.models.ai_employee import AIEmployee
from backend.models.tool_catalog import ToolCatalog
from backend.models.tool_connection import ToolConnection
from backend.models.workspace import Workspace
from backend.agent.agent_brain import agent_brain
from backend.services.nango_service import nango_service


logger = logging.getLogger(__name__)

SYSTEM_USER_ID = UUID("11111111-1111-1111-1111-111111111111")

_worker_lock = threading.Lock()
_worker_started = False


def _failure_disable_threshold() -> int:
    raw = (os.getenv("AGENT_TASK_FAILURE_DISABLE_THRESHOLD") or "3").strip()
    try:
        return max(1, int(raw))
    except ValueError:
        return 3


def _mark_task_success(task: AgentTask, outcome: Dict[str, Any]) -> None:
    state = task.runtime_state if isinstance(task.runtime_state, dict) else {}
    state["last_status"] = str(outcome.get("status") or "unknown")
    state["last_evaluation"] = outcome.get("evaluation") or {}
    state["last_result"] = outcome.get("result") or {}
    state["consecutive_failures"] = 0
    state.pop("last_error", None)
    state.pop("disabled_reason", None)
    state.pop("disabled_at", None)
    task.runtime_state = state


def _mark_task_failure(task: AgentTask, error_message: str) -> None:
    state = task.runtime_state if isinstance(task.runtime_state, dict) else {}
    failures = int(state.get("consecutive_failures") or 0) + 1
    state["consecutive_failures"] = failures
    state["last_error"] = str(error_message or "Task execution failed")
    state["last_status"] = "failed"
    state["last_failed_at"] = datetime.utcnow().isoformat()

    threshold = _failure_disable_threshold()
    if failures >= threshold:
        task.status = "disabled"
        state["disabled_reason"] = f"Auto-disabled after {failures} consecutive failures"
        state["disabled_at"] = datetime.utcnow().isoformat()

    task.runtime_state = state


def should_run(task: AgentTask, now: Optional[datetime] = None, trigger_fired: bool = False) -> bool:
    current_time = now or datetime.utcnow()
    schedule = str(task.schedule or "once").strip().lower()

    if schedule == "once":
        return task.last_run_at is None

    if schedule == "interval":
        interval_raw = task.interval_seconds
        if interval_raw is None:
            return False
        try:
            interval_seconds = max(1, int(interval_raw))
        except (TypeError, ValueError):
            return False

        if task.last_run_at is None:
            return True
        elapsed_seconds = (current_time - task.last_run_at).total_seconds()
        return elapsed_seconds >= interval_seconds

    if schedule == "trigger":
        return bool(trigger_fired)

    return False


def _build_worker_auth(employee: AIEmployee) -> Dict[str, Any]:
    workspace_id = str(employee.workspace_id) if getattr(employee, "workspace_id", None) else None
    return {
        "org_id": str(employee.org_id),
        "workspace_id": workspace_id,
    }


def _resolve_effective_workspace_id(db: Session, *, task: AgentTask, employee: AIEmployee) -> UUID:
    candidate_ids: list[UUID] = []
    if task.workspace_id is not None:
        candidate_ids.append(task.workspace_id)
    if employee.workspace_id is not None and employee.workspace_id not in candidate_ids:
        candidate_ids.append(employee.workspace_id)

    for candidate in candidate_ids:
        workspace = db.query(Workspace).filter(Workspace.id == candidate).first()
        if workspace is not None:
            # Backfill missing org ownership when legacy workspaces were created without org_id.
            if workspace.org_id is None:
                workspace.org_id = employee.org_id
                db.add(workspace)

            if workspace.org_id != employee.org_id:
                continue

            if task.workspace_id != workspace.id:
                task.workspace_id = workspace.id
            if employee.workspace_id != workspace.id:
                employee.workspace_id = workspace.id
                db.add(employee)
            db.add(task)
            return workspace.id

    fallback_workspace = (
        db.query(Workspace)
        .filter(
            Workspace.org_id == employee.org_id,
            Workspace.status == "active",
        )
        .order_by(Workspace.created_at.asc())
        .first()
    )
    if fallback_workspace is None:
        fallback_workspace = (
            db.query(Workspace)
            .filter(Workspace.org_id == employee.org_id)
            .order_by(Workspace.created_at.asc())
            .first()
        )

    if fallback_workspace is None:
        fallback_workspace = Workspace(
            org_id=employee.org_id,
            name="Default Workspace",
            status="active",
        )
        db.add(fallback_workspace)
        db.flush()

    task.workspace_id = fallback_workspace.id
    employee.workspace_id = fallback_workspace.id
    db.add(employee)
    db.add(task)
    return fallback_workspace.id


def _load_nango_jira_connection(db: Session, org_id: str) -> Optional[Dict[str, Any]]:
    from sqlalchemy import text
    row = db.execute(
        text(
            "SELECT connection_id, cloud_id FROM connections "
            "WHERE org_id = :org_id AND tool = 'jira' LIMIT 1"
        ),
        {"org_id": org_id},
    ).mappings().first()
    return dict(row) if row else None


def detect_new_jira_ticket(db: Session, task: AgentTask) -> bool:
    workspace_id = task.workspace_id
    if workspace_id is None:
        return False

    employee = db.query(AIEmployee).filter(AIEmployee.id == task.employee_id).first()
    if not employee:
        return False

    nango_conn = _load_nango_jira_connection(db, str(employee.org_id))
    if not nango_conn:
        return False

    trigger_config = task.trigger_config if isinstance(task.trigger_config, dict) else {}
    jql = str(trigger_config.get("jql") or "updated >= -5m ORDER BY updated DESC").strip()
    max_results_raw = trigger_config.get("max_results")
    try:
        max_results = max(1, int(max_results_raw)) if max_results_raw is not None else 1
    except (TypeError, ValueError):
        max_results = 1

    try:
        response = nango_service.execute_proxy_request(
            connection_id=nango_conn["connection_id"],
            provider="jira",
            endpoint="/rest/api/3/search",
            method="GET",
            params={"jql": jql, "maxResults": max_results},
            cloud_id=nango_conn.get("cloud_id"),
        )
    except Exception:
        return False

    issues = (response or {}).get("issues") or []
    latest_ticket_key = None
    if issues and isinstance(issues[0], dict):
        latest_ticket_key = str(issues[0].get("key") or "").strip() or None

    state = task.runtime_state if isinstance(task.runtime_state, dict) else {}
    previous_ticket_key = str(state.get("last_ticket_key") or "").strip() or None
    state["last_checked_at"] = datetime.utcnow().isoformat()
    if latest_ticket_key:
        state["last_ticket_key"] = latest_ticket_key
    task.runtime_state = state

    if not latest_ticket_key:
        return False
    if previous_ticket_key is None:
        return True
    return previous_ticket_key != latest_ticket_key


def _run_task(db: Session, task: AgentTask) -> Dict[str, Any]:
    employee = (
        db.query(AIEmployee)
        .filter(
            AIEmployee.id == task.employee_id,
            AIEmployee.status == "active",
        )
        .first()
    )
    if employee is None:
        logger.warning("Skipping agent task %s because employee is not active", task.id)
        raise RuntimeError("Employee is not active")

    effective_workspace_id = _resolve_effective_workspace_id(db, task=task, employee=employee)

    auth = _build_worker_auth(employee)
    outcome: Dict[str, Any]
    try:
        outcome = agent_brain.run(
            db=db,
            employee=employee,
            query=task.input_text or "",
            user_id=str(SYSTEM_USER_ID),
            org_id=str(employee.org_id),
            workspace_id=str(effective_workspace_id),
        )
        # Normalise brain output to match expected shape
        if "status" not in outcome:
            outcome["status"] = "completed" if outcome.get("tool_result") else "failed"
    except Exception as exc:
        logger.warning(
            "Agent brain failed for task %s (input: %s). Error: %s",
            task.id,
            task.input_text[:100] if task.input_text else "N/A",
            str(exc),
            exc_info=True,
        )
        outcome = {
            "status": "failed",
            "result": {"error": str(exc)},
            "evaluation": {"success": False},
            "stop_reason": f"Agent execution failed: {str(exc)}",
        }

    outcome_status = str(outcome.get("status") or "failed").strip().lower()
    if outcome_status == "completed":
        _mark_task_success(task, outcome)
    else:
        _mark_task_failure(task, outcome.get("stop_reason") or "Task execution returned non-completed status")

    task.last_run_at = datetime.utcnow()

    if str(task.schedule or "").strip().lower() == "once" and outcome_status == "completed":
        task.status = "completed"

    return outcome


def run_task_cycle_once(db: Session) -> int:
    legacy_rows = db.query(AgentTask).filter(AgentTask.status == "active").all()
    if legacy_rows:
        for row in legacy_rows:
            row.status = "running"
            db.add(row)
        db.commit()

    now = datetime.utcnow()
    tasks = (
        db.query(AgentTask)
        .filter(AgentTask.status == "running")
        .order_by(AgentTask.created_at.asc())
        .all()
    )

    executed = 0
    for task in tasks:
        try:
            schedule = str(task.schedule or "once").strip().lower()
            trigger_fired = False
            if schedule == "trigger":
                connector = str(task.trigger_connector or "jira").strip().lower() or "jira"
                if connector == "jira":
                    trigger_fired = detect_new_jira_ticket(db, task)

            if not should_run(task, now=now, trigger_fired=trigger_fired):
                continue

            _run_task(db, task)
            db.add(task)
            db.commit()
            executed += 1
        except Exception as exc:
            db.rollback()
            failed_task = db.query(AgentTask).filter(AgentTask.id == task.id).first()
            if failed_task is not None:
                _mark_task_failure(failed_task, str(exc))
                failed_task.last_run_at = datetime.utcnow()
                db.add(failed_task)
                try:
                    db.commit()
                except Exception:
                    db.rollback()
            logger.exception("Task runner failed for task %s: %s", task.id, exc)
    return executed


def run_task_loop() -> None:
    poll_seconds_raw = (os.getenv("AGENT_TASK_POLL_SECONDS") or "10").strip()
    try:
        poll_seconds = max(2, int(poll_seconds_raw))
    except ValueError:
        poll_seconds = 10

    logger.info("Agent task worker started with poll interval %ss", poll_seconds)
    while True:
        db = SessionLocal()
        try:
            executed = run_task_cycle_once(db)
            if executed:
                logger.info("Agent task worker executed %s task(s)", executed)
        except Exception as exc:
            logger.exception("Task worker cycle failed: %s", exc)
        finally:
            db.close()
        time.sleep(poll_seconds)


def start_background_task_worker() -> bool:
    global _worker_started
    with _worker_lock:
        if _worker_started:
            return False
        thread = threading.Thread(target=run_task_loop, daemon=True, name="agent-task-runner")
        thread.start()
        _worker_started = True
        return True
