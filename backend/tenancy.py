from __future__ import annotations

from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

try:
    from models.ai_employee import AIEmployee
    from models.draft import Draft
    from models.employee_training_profile import EmployeeTrainingProfile
    from models.meeting import Meeting
    from models.task import Task
    from models.task_artifact import TaskArtifact
    from models.tool_execution import ToolApprovalRequest
    from models.trigger import Trigger
    from models.workflow import Workflow, WorkflowRun
    from models.workspace import Workspace
except ImportError:
    from backend.models.ai_employee import AIEmployee
    from backend.models.draft import Draft
    from backend.models.employee_training_profile import EmployeeTrainingProfile
    from backend.models.meeting import Meeting
    from backend.models.task import Task
    from backend.models.task_artifact import TaskArtifact
    from backend.models.tool_execution import ToolApprovalRequest
    from backend.models.trigger import Trigger
    from backend.models.workflow import Workflow, WorkflowRun
    from backend.models.workspace import Workspace


def _parse_uuid(value: Any, detail: str = "Invalid identity context") -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=401, detail=detail) from exc


def current_org_id(current_user: Dict[str, Any]) -> UUID:
    return _parse_uuid(current_user.get("org_id"), "Missing or invalid org context")


def current_workspace_id(current_user: Dict[str, Any]) -> Optional[UUID]:
    raw = current_user.get("workspace_id")
    if not raw:
        return None
    return _parse_uuid(raw, "Invalid workspace context")


def require_workspace_access(db: Session, current_user: Dict[str, Any], workspace_id: UUID) -> Workspace:
    org_id = current_org_id(current_user)
    workspace_scope = current_workspace_id(current_user)

    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")

    if workspace.org_id is None:
        raise HTTPException(status_code=403, detail="Workspace ownership is not configured")

    if workspace.org_id != org_id:
        raise HTTPException(status_code=404, detail="Workspace not found")

    if workspace_scope and workspace.id != workspace_scope:
        raise HTTPException(status_code=403, detail="Workspace access denied")

    return workspace


def require_employee_access(db: Session, current_user: Dict[str, Any], employee_id: UUID) -> AIEmployee:
    org_id = current_org_id(current_user)
    workspace_scope = current_workspace_id(current_user)

    employee = (
        db.query(AIEmployee)
        .filter(
            AIEmployee.id == employee_id,
            AIEmployee.org_id == org_id,
        )
        .first()
    )
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    if workspace_scope:
        if employee.workspace_id is None:
            raise HTTPException(status_code=403, detail="Employee is not assigned to the current workspace")
        if employee.workspace_id != workspace_scope:
            raise HTTPException(status_code=404, detail="Employee not found")

    if employee.workspace_id:
        require_workspace_access(db, current_user, employee.workspace_id)

    return employee


def require_task_access(db: Session, current_user: Dict[str, Any], task_id: UUID) -> Task:
    org_id = current_org_id(current_user)
    workspace_scope = current_workspace_id(current_user)

    task = (
        db.query(Task)
        .join(AIEmployee, Task.employee_id == AIEmployee.id)
        .filter(
            Task.id == task_id,
            AIEmployee.org_id == org_id,
        )
        .first()
    )
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.workspace_id:
        require_workspace_access(db, current_user, task.workspace_id)
        if workspace_scope and task.workspace_id != workspace_scope:
            raise HTTPException(status_code=404, detail="Task not found")

    return task


def require_training_profile_access(
    db: Session,
    current_user: Dict[str, Any],
    profile_id: UUID,
) -> EmployeeTrainingProfile:
    profile = (
        db.query(EmployeeTrainingProfile)
        .filter(EmployeeTrainingProfile.id == profile_id)
        .first()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Training profile not found")

    require_workspace_access(db, current_user, profile.workspace_id)
    return profile


def require_draft_access(db: Session, current_user: Dict[str, Any], draft_id: UUID) -> Draft:
    org_id = current_org_id(current_user)
    draft = (
        db.query(Draft)
        .filter(
            Draft.id == draft_id,
            Draft.org_id == org_id,
        )
        .first()
    )
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")

    require_employee_access(db, current_user, draft.employee_id)
    return draft


def require_meeting_access(db: Session, current_user: Dict[str, Any], meeting_id: UUID) -> Meeting:
    org_id = current_org_id(current_user)
    meeting = (
        db.query(Meeting)
        .filter(
            Meeting.id == meeting_id,
            Meeting.org_id == org_id,
        )
        .first()
    )
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    require_employee_access(db, current_user, meeting.employee_id)
    return meeting


def require_workflow_access(db: Session, current_user: Dict[str, Any], workflow_id: UUID) -> Workflow:
    org_id = current_org_id(current_user)
    workflow = (
        db.query(Workflow)
        .filter(
            Workflow.id == workflow_id,
            Workflow.org_id == org_id,
        )
        .first()
    )
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    require_employee_access(db, current_user, workflow.employee_id)
    return workflow


def require_workflow_run_access(db: Session, current_user: Dict[str, Any], run_id: UUID) -> WorkflowRun:
    org_id = current_org_id(current_user)
    run = (
        db.query(WorkflowRun)
        .filter(
            WorkflowRun.id == run_id,
            WorkflowRun.org_id == org_id,
        )
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Workflow run not found")

    require_employee_access(db, current_user, run.employee_id)
    return run


def require_approval_access(
    db: Session,
    current_user: Dict[str, Any],
    approval_id: UUID,
) -> ToolApprovalRequest:
    org_id = current_org_id(current_user)
    approval = (
        db.query(ToolApprovalRequest)
        .filter(
            ToolApprovalRequest.id == approval_id,
            ToolApprovalRequest.org_id == org_id,
        )
        .first()
    )
    if not approval:
        raise HTTPException(status_code=404, detail="Approval request not found")

    require_employee_access(db, current_user, approval.employee_id)
    return approval


def require_artifact_access(db: Session, current_user: Dict[str, Any], artifact_id: UUID) -> TaskArtifact:
    org_id = current_org_id(current_user)
    artifact = (
        db.query(TaskArtifact)
        .filter(
            TaskArtifact.id == artifact_id,
            TaskArtifact.org_id == org_id,
        )
        .first()
    )
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")

    require_employee_access(db, current_user, artifact.employee_id)
    return artifact


def require_trigger_access(db: Session, current_user: Dict[str, Any], trigger_id: UUID) -> Trigger:
    org_id = current_org_id(current_user)
    trigger = (
        db.query(Trigger)
        .filter(
            Trigger.id == trigger_id,
            Trigger.org_id == org_id,
        )
        .first()
    )
    if not trigger:
        raise HTTPException(status_code=404, detail="Trigger not found")

    require_employee_access(db, current_user, trigger.employee_id)
    return trigger
