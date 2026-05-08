from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.dependencies import get_db
from backend.models.tool_catalog import ToolCatalog
from backend.models.tool_execution_log import ToolExecutionLog
from backend.models.tool_approval_request import ToolApprovalRequest
from backend.services.tool_execution_service import ToolExecutionService
from backend.services.tool_permission_service import ToolPermissionService
from backend.schemas.tool_schema import (
    ConnectorApprovalDecisionRequest,
    EmployeeToolPermissionUpsertRequest,
)


router = APIRouter(prefix="/api/tools", tags=["tools"])
public_router = APIRouter(tags=["tools"])


def _serialize_catalog(row: ToolCatalog) -> Dict[str, Any]:
    return {
        "id": str(row.id),
        "key": row.key,
        "name": row.name,
        "category": row.category,
        "auth_type": row.auth_type,
        "description": row.description,
        "status": row.status,
    }


def _serialize_log(log: ToolExecutionLog) -> Dict[str, Any]:
    return {
        "id": str(log.id),
        "workspace_id": str(log.workspace_id) if log.workspace_id else None,
        "employee_id": str(log.employee_id) if log.employee_id else None,
        "tool_key": log.tool_key,
        "action_name": log.action_name,
        "execution_status": log.execution_status,
        "success": log.success,
        "error_message": log.error_message,
        "duration_ms": log.duration_ms,
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }


def _serialize_approval(approval: ToolApprovalRequest) -> Dict[str, Any]:
    return {
        "id": str(approval.id),
        "workspace_id": str(approval.workspace_id) if approval.workspace_id else None,
        "employee_id": str(approval.employee_id) if approval.employee_id else None,
        "tool_key": approval.tool_key,
        "action_name": approval.action_name,
        "status": approval.status,
        "reason": approval.reason,
        "risk_level": approval.risk_level,
        "requested_at": approval.requested_at.isoformat() if approval.requested_at else None,
        "decided_at": approval.decided_at.isoformat() if approval.decided_at else None,
    }


def _serialize_permission(row: Any) -> Dict[str, Any]:
    return {
        "id": str(row.id),
        "workspace_id": str(row.workspace_id),
        "employee_id": str(row.employee_id),
        "connection_id": str(row.connection_id),
        "allowed_actions": row.allowed_actions_json or [],
        "approval_required_actions": row.approval_required_actions_json or [],
        "blocked_actions": row.blocked_actions_json or [],
    }


# ── Tool catalog ─────────────────────────────────────────────────────────────

@router.get("")
def list_tool_catalog(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    rows = db.query(ToolCatalog).filter(ToolCatalog.status == "active").all()
    return [_serialize_catalog(row) for row in rows]


# ── Execution logs ────────────────────────────────────────────────────────────

@router.get("/executions/v2")
def list_execution_logs(
    workspace_id: UUID = Query(...),
    employee_id: Optional[UUID] = Query(default=None),
    status_filter: Optional[str] = Query(default=None),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    service = ToolExecutionService(db)
    logs = service.list_logs(
        auth=auth,
        workspace_id=workspace_id,
        employee_id=employee_id,
        status_filter=status_filter,
    )
    return [_serialize_log(row) for row in logs]


@router.get("/connection-executions")
def list_connection_executions(
    workspace_id: UUID = Query(...),
    employee_id: Optional[UUID] = Query(default=None),
    status_filter: Optional[str] = Query(default=None),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    service = ToolExecutionService(db)
    logs = service.list_logs(
        auth=auth,
        workspace_id=workspace_id,
        employee_id=employee_id,
        status_filter=status_filter,
    )
    return [_serialize_log(row) for row in logs]


# ── Approvals ─────────────────────────────────────────────────────────────────

@router.get("/approvals/v2")
def list_approvals(
    workspace_id: UUID = Query(...),
    status_filter: Optional[str] = Query(default=None),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    service = ToolExecutionService(db)
    approvals = service.list_approvals(
        auth=auth,
        workspace_id=workspace_id,
        status_filter=status_filter,
    )
    return [_serialize_approval(row) for row in approvals]


@router.get("/approval-requests")
def list_approval_requests(
    workspace_id: UUID = Query(...),
    status_filter: Optional[str] = Query(default=None),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    service = ToolExecutionService(db)
    approvals = service.list_approvals(
        auth=auth,
        workspace_id=workspace_id,
        status_filter=status_filter,
    )
    return [_serialize_approval(row) for row in approvals]


@router.post("/approvals/{approval_id}/decision/v2")
def decide_approval(
    approval_id: UUID,
    payload: ConnectorApprovalDecisionRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    decision = (payload.decision or "").strip().lower()
    if decision not in {"approve", "reject", "approved", "rejected"}:
        raise HTTPException(status_code=400, detail="decision must be approve or reject")
    normalized = "approved" if decision in {"approve", "approved"} else "rejected"
    service = ToolExecutionService(db)
    return service.decide_approval(
        auth=auth,
        workspace_id=payload.workspace_id,
        approval_id=approval_id,
        decision=normalized,
        notes=payload.notes,
    )


@router.post("/approval-requests/{approval_id}/decision")
def decide_approval_request(
    approval_id: UUID,
    payload: ConnectorApprovalDecisionRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    decision = (payload.decision or "").strip().lower()
    if decision not in {"approve", "reject", "approved", "rejected"}:
        raise HTTPException(status_code=400, detail="decision must be approve or reject")
    normalized = "approved" if decision in {"approve", "approved"} else "rejected"
    service = ToolExecutionService(db)
    return service.decide_approval(
        auth=auth,
        workspace_id=payload.workspace_id,
        approval_id=approval_id,
        decision=normalized,
        notes=payload.notes,
    )


# ── Employee tool permissions ─────────────────────────────────────────────────

@router.get("/employees/{employee_id}/permissions")
def list_employee_permissions(
    employee_id: UUID,
    workspace_id: UUID = Query(...),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    service = ToolPermissionService(db)
    rows = service.list_employee_permissions(
        auth=auth,
        workspace_id=workspace_id,
        employee_id=employee_id,
    )
    return [_serialize_permission(row) for row in rows]


@router.put("/employees/{employee_id}/permissions")
def upsert_employee_permission(
    employee_id: UUID,
    payload: EmployeeToolPermissionUpsertRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if employee_id != payload.employee_id:
        raise HTTPException(status_code=400, detail="employee_id path and body must match")
    service = ToolPermissionService(db)
    row = service.upsert_permission(
        auth=auth,
        workspace_id=payload.workspace_id,
        employee_id=payload.employee_id,
        connection_id=payload.connection_id,
        allowed_actions=payload.allowed_actions,
        approval_required_actions=payload.approval_required_actions,
        blocked_actions=payload.blocked_actions,
    )
    return _serialize_permission(row)
