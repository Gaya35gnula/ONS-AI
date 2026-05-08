from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.models.ai_employee import AIEmployee
from backend.models.tool_approval_request import ToolApprovalRequest
from backend.models.tool_execution_log import ToolExecutionLog
from backend.models.user import User
from backend.tenancy import require_approval_access, require_employee_access, require_workspace_access


def _parse_uuid(raw: Any, field_name: str) -> UUID:
    try:
        return UUID(str(raw))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid {field_name}") from exc


def _sanitize_payload(payload: Any) -> Any:
    if isinstance(payload, dict):
        redacted: Dict[str, Any] = {}
        for key, value in payload.items():
            if str(key).lower() in {
                "authorization", "api_key", "token", "secret",
                "access_token", "refresh_token", "password",
            }:
                redacted[str(key)] = "***redacted***"
                continue
            redacted[str(key)] = _sanitize_payload(value)
        return redacted
    if isinstance(payload, list):
        return [_sanitize_payload(item) for item in payload]
    return payload


class ToolExecutionService:
    def __init__(self, db: Session):
        self.db = db

    def decide_approval(
        self,
        *,
        auth: Dict[str, Any],
        workspace_id: UUID,
        approval_id: UUID,
        decision: str,
        notes: Optional[str],
    ) -> Dict[str, Any]:
        require_workspace_access(self.db, auth, workspace_id)
        approval = require_approval_access(self.db, auth, approval_id)

        if approval.status != "pending":
            raise HTTPException(status_code=400, detail="Approval request is already decided")
        if approval.workspace_id and approval.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Approval request not found")

        user_id = _parse_uuid(auth.get("user_id"), "user_id")
        org_id = _parse_uuid(auth.get("org_id"), "org_id")
        approver = self.db.query(User).filter(User.id == user_id, User.org_id == org_id).first()
        if not approver:
            raise HTTPException(status_code=403, detail="User is not authorized to decide approvals")

        normalized = (decision or "").strip().lower()
        if normalized not in {"approved", "rejected"}:
            raise HTTPException(status_code=400, detail="Decision must be 'approved' or 'rejected'")

        approval.status = normalized
        approval.decided_by = approver.id
        approval.decided_at = datetime.utcnow()
        if notes:
            reason = (approval.reason or "").strip()
            approval.reason = f"{reason}\nDecision note: {notes}".strip()
        self.db.add(approval)
        self.db.commit()

        return {
            "status": normalized,
            "approval_request_id": str(approval.id),
            "decided_by": str(approver.id),
            "decided_at": approval.decided_at.isoformat(),
        }

    def list_logs(
        self,
        *,
        auth: Dict[str, Any],
        workspace_id: UUID,
        employee_id: Optional[UUID],
        status_filter: Optional[str],
    ) -> List[ToolExecutionLog]:
        require_workspace_access(self.db, auth, workspace_id)
        query = self.db.query(ToolExecutionLog).filter(
            ToolExecutionLog.workspace_id == workspace_id
        )

        if employee_id:
            employee = require_employee_access(self.db, auth, employee_id)
            query = query.filter(ToolExecutionLog.employee_id == employee.id)

        normalized_status = (status_filter or "").strip().lower()
        if normalized_status:
            query = query.filter(ToolExecutionLog.execution_status == normalized_status)

        return query.order_by(ToolExecutionLog.created_at.desc()).limit(100).all()

    def list_approvals(
        self,
        *,
        auth: Dict[str, Any],
        workspace_id: UUID,
        status_filter: Optional[str],
    ) -> List[ToolApprovalRequest]:
        require_workspace_access(self.db, auth, workspace_id)
        query = self.db.query(ToolApprovalRequest).filter(
            ToolApprovalRequest.workspace_id == workspace_id
        )

        normalized_status = (status_filter or "").strip().lower()
        if normalized_status:
            query = query.filter(ToolApprovalRequest.status == normalized_status)

        return query.order_by(ToolApprovalRequest.requested_at.desc()).limit(100).all()

    def retry_execution(
        self,
        *,
        auth: Dict[str, Any],
        execution_id: UUID,
        reason: Optional[str],
    ) -> Dict[str, Any]:
        source_log = self.db.query(ToolExecutionLog).filter(
            ToolExecutionLog.id == execution_id
        ).first()
        if source_log is None:
            raise HTTPException(status_code=404, detail="Execution log not found")

        execution_status = str(source_log.execution_status or "").strip().lower()
        if execution_status not in {"failed", "pending_approval", "approval_required"}:
            raise HTTPException(
                status_code=400,
                detail="Only failed or pending-approval executions can be retried",
            )

        source_log.execution_status = "queued_for_retry"
        source_log.retry_count = int(source_log.retry_count or 0) + 1
        if reason:
            source_log.error_message = f"Retry requested: {reason}"
        self.db.add(source_log)
        self.db.commit()

        return {
            "status": "queued_for_retry",
            "execution_id": str(execution_id),
            "retry_count": source_log.retry_count,
        }

    def record_log(
        self,
        *,
        workspace_id: UUID,
        employee_id: UUID,
        connection_id: Optional[UUID],
        tool_key: str,
        action_name: str,
        request_payload: Dict[str, Any],
        response_payload: Dict[str, Any],
        execution_status: str,
        success: bool,
        approval_request_id: Optional[UUID] = None,
        task_id: Optional[UUID] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
        duration_ms: Optional[int] = None,
        response_status: Optional[int] = None,
        error_message: Optional[str] = None,
        error_category: Optional[str] = None,
    ) -> ToolExecutionLog:
        log = ToolExecutionLog(
            workspace_id=workspace_id,
            employee_id=employee_id,
            task_id=task_id,
            connection_id=connection_id,
            tool_key=tool_key,
            action_name=action_name,
            request_payload_json=_sanitize_payload(request_payload),
            response_payload_json=_sanitize_payload(response_payload),
            execution_status=execution_status,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=duration_ms,
            approval_request_id=approval_request_id,
            response_status=response_status,
            response_time_ms=duration_ms,
            success=bool(success),
            error_message=error_message,
            error_category=error_category,
            retry_count=0,
            circuit_blocked=False,
        )
        self.db.add(log)
        return log
