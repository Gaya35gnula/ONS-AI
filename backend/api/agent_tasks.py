from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.dependencies import get_db
from backend.models.agent_task import AgentTask
from backend.models.ai_employee import AIEmployee


router = APIRouter(prefix="/agent-tasks", tags=["agent-tasks"])


class AgentTaskCreateRequest(BaseModel):
    workspace_id: UUID
    employee_id: UUID
    title: str
    input_text: str
    schedule: Literal["once", "interval", "trigger"] = "once"
    interval_seconds: Optional[int] = Field(default=None, ge=1)
    trigger_connector: Optional[Literal["jira"]] = "jira"
    trigger_config: Dict[str, Any] = Field(default_factory=dict)


class AgentTaskResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    employee_id: UUID
    title: str
    input_text: str
    schedule: str
    interval_seconds: Optional[int] = None
    trigger_connector: Optional[str] = None
    trigger_config: Dict[str, Any] = Field(default_factory=dict)
    status: str
    runtime_state: Dict[str, Any] = Field(default_factory=dict)
    last_run_at: Optional[datetime] = None
    created_at: datetime


class AgentTaskControlRequest(BaseModel):
    action: Literal["pause", "resume", "stop"]


def _serialize_task(task: AgentTask) -> Dict[str, Any]:
    return {
        "id": task.id,
        "workspace_id": task.workspace_id,
        "employee_id": task.employee_id,
        "title": task.title,
        "input_text": task.input_text,
        "schedule": task.schedule,
        "interval_seconds": task.interval_seconds,
        "trigger_connector": task.trigger_connector,
        "trigger_config": task.trigger_config or {},
        "status": task.status,
        "runtime_state": task.runtime_state or {},
        "last_run_at": task.last_run_at,
        "created_at": task.created_at,
    }


@router.post("", response_model=AgentTaskResponse, status_code=status.HTTP_201_CREATED)
def create_agent_task(
    payload: AgentTaskCreateRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentTaskResponse:
    if payload.schedule == "interval" and payload.interval_seconds is None:
        raise HTTPException(status_code=400, detail="interval_seconds is required for interval schedule")

    employee = (
        db.query(AIEmployee)
        .filter(
            AIEmployee.id == payload.employee_id,
            AIEmployee.workspace_id == payload.workspace_id,
            AIEmployee.org_id == UUID(auth["org_id"]),
        )
        .first()
    )
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    task = AgentTask(
        workspace_id=payload.workspace_id,
        employee_id=payload.employee_id,
        title=payload.title.strip(),
        input_text=payload.input_text.strip(),
        schedule=payload.schedule,
        interval_seconds=payload.interval_seconds,
        trigger_connector=payload.trigger_connector,
        trigger_config=payload.trigger_config,
        status="running",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return AgentTaskResponse(**_serialize_task(task))


@router.get("", response_model=list[AgentTaskResponse])
def list_agent_tasks(
    workspace_id: Optional[UUID] = None,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AgentTaskResponse]:
    query = (
        db.query(AgentTask)
        .join(AIEmployee, AgentTask.employee_id == AIEmployee.id)
        .filter(AIEmployee.org_id == UUID(auth["org_id"]))
    )
    if workspace_id is not None:
        query = query.filter(AgentTask.workspace_id == workspace_id)

    rows = query.order_by(AgentTask.created_at.desc()).limit(200).all()
    return [AgentTaskResponse(**_serialize_task(row)) for row in rows]


@router.post("/{task_id}/control", response_model=AgentTaskResponse)
def control_agent_task(
    task_id: UUID,
    payload: AgentTaskControlRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentTaskResponse:
    org_id = UUID(auth["org_id"])
    task = (
        db.query(AgentTask)
        .join(AIEmployee, AgentTask.employee_id == AIEmployee.id)
        .filter(
            AgentTask.id == task_id,
            AIEmployee.org_id == org_id,
        )
        .first()
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Agent task not found")

    action = payload.action
    if action == "pause":
        task.status = "paused"
    elif action == "resume":
        task.status = "running"
    elif action == "stop":
        task.status = "stopped"

    state = task.runtime_state if isinstance(task.runtime_state, dict) else {}
    state["last_control_action"] = action
    state["last_control_at"] = datetime.utcnow().isoformat()
    task.runtime_state = state

    db.add(task)
    db.commit()
    db.refresh(task)
    return AgentTaskResponse(**_serialize_task(task))
