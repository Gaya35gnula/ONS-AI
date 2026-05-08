from __future__ import annotations

from typing import Any, Dict
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.models.ai_employee import AIEmployee
from backend.models.employee_tool_permission import EmployeeToolPermission
from backend.models.tool_connection import ToolConnection
from backend.tenancy import require_employee_access, require_workspace_access


def _normalize_actions(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    normalized: list[str] = []
    seen: set[str] = set()
    for item in values:
        action = str(item or "").strip().lower()
        if not action or action in seen:
            continue
        seen.add(action)
        normalized.append(action)
    return normalized


class ToolPermissionService:
    def __init__(self, db: Session):
        self.db = db

    def list_employee_permissions(
        self,
        *,
        auth: Dict[str, Any],
        workspace_id: UUID,
        employee_id: UUID,
    ) -> list[EmployeeToolPermission]:
        require_workspace_access(self.db, auth, workspace_id)
        employee = require_employee_access(self.db, auth, employee_id)
        if employee.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Employee not found")

        return (
            self.db.query(EmployeeToolPermission)
            .filter(
                EmployeeToolPermission.workspace_id == workspace_id,
                EmployeeToolPermission.employee_id == employee.id,
            )
            .order_by(EmployeeToolPermission.created_at.desc())
            .all()
        )

    def upsert_permission(
        self,
        *,
        auth: Dict[str, Any],
        workspace_id: UUID,
        employee_id: UUID,
        connection_id: UUID,
        allowed_actions: Any,
        approval_required_actions: Any,
        blocked_actions: Any,
    ) -> EmployeeToolPermission:
        require_workspace_access(self.db, auth, workspace_id)
        employee = require_employee_access(self.db, auth, employee_id)
        if employee.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Employee not found")

        connection = (
            self.db.query(ToolConnection)
            .filter(
                ToolConnection.id == connection_id,
                ToolConnection.workspace_id == workspace_id,
            )
            .first()
        )
        if not connection:
            raise HTTPException(status_code=404, detail="Connection not found")

        allowed = _normalize_actions(allowed_actions)
        approval_required = _normalize_actions(approval_required_actions)
        blocked = _normalize_actions(blocked_actions)

        row = (
            self.db.query(EmployeeToolPermission)
            .filter(
                EmployeeToolPermission.workspace_id == workspace_id,
                EmployeeToolPermission.employee_id == employee.id,
                EmployeeToolPermission.connection_id == connection.id,
            )
            .first()
        )
        if row is None:
            row = EmployeeToolPermission(
                workspace_id=workspace_id,
                employee_id=employee.id,
                connection_id=connection.id,
                allowed_actions_json=allowed,
                approval_required_actions_json=approval_required,
                blocked_actions_json=blocked,
            )
        else:
            row.allowed_actions_json = allowed
            row.approval_required_actions_json = approval_required
            row.blocked_actions_json = blocked

        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def assign_connection_to_employee(
        self,
        *,
        auth: Dict[str, Any],
        workspace_id: UUID,
        employee_id: UUID,
        connection_id: UUID,
    ) -> EmployeeToolPermission:
        return self.upsert_permission(
            auth=auth,
            workspace_id=workspace_id,
            employee_id=employee_id,
            connection_id=connection_id,
            allowed_actions=[],
            approval_required_actions=[],
            blocked_actions=[],
        )

    def resolve_permission(
        self,
        *,
        workspace_id: UUID,
        employee: AIEmployee,
        connection_id: UUID,
    ) -> EmployeeToolPermission:
        row = (
            self.db.query(EmployeeToolPermission)
            .filter(
                EmployeeToolPermission.workspace_id == workspace_id,
                EmployeeToolPermission.employee_id == employee.id,
                EmployeeToolPermission.connection_id == connection_id,
            )
            .first()
        )
        if not row:
            raise HTTPException(status_code=403, detail="Employee does not have tool permission for this connection")
        return row

    def validate_action_allowed(self, *, permission: EmployeeToolPermission, action_name: str) -> tuple[bool, str]:
        normalized_action = (action_name or "").strip().lower()
        blocked = set(permission.blocked_actions_json or [])
        if normalized_action in blocked:
            return False, "blocked"

        allowed = set(permission.allowed_actions_json or [])
        if normalized_action not in allowed:
            return False, "not_allowed"

        return True, "allowed"
