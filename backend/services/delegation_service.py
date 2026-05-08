from typing import Any

try:
    from models.employee_delegation import EmployeeDelegation
except ImportError:
    from backend.models.employee_delegation import EmployeeDelegation


def create_delegation(
    db: Any,
    *,
    workspace_id: Any,
    parent_task_id: Any,
    requesting_employee_id: Any,
    target_employee_id: Any,
    request_type: str,
    payload: dict | None = None,
) -> EmployeeDelegation:
    delegation = EmployeeDelegation(
        workspace_id=workspace_id,
        parent_task_id=parent_task_id,
        requesting_employee_id=requesting_employee_id,
        target_employee_id=target_employee_id,
        request_type=request_type,
        payload=payload or {},
        status="pending",
    )
    db.add(delegation)
    db.commit()
    db.refresh(delegation)
    return delegation


def update_delegation_status(db: Any, delegation_id: Any, status: str) -> EmployeeDelegation | None:
    delegation = db.query(EmployeeDelegation).filter(EmployeeDelegation.id == delegation_id).first()
    if delegation is None:
        return None
    delegation.status = status
    db.commit()
    db.refresh(delegation)
    return delegation
