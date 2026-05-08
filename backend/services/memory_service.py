from typing import Any
from datetime import date, datetime
from uuid import UUID

try:
    from models.employee_memory import EmployeeMemory
    from models.agent_memory import AgentMemory
except ImportError:
    from backend.models.employee_memory import EmployeeMemory
    from backend.models.agent_memory import AgentMemory


def store_employee_memory(db: Any, employee_id: Any, content: dict, memory_type: str = "observation", task_id: Any = None) -> EmployeeMemory:
    memory = EmployeeMemory(
        employee_id=employee_id,
        task_id=task_id,
        memory_type=memory_type,
        content=content,
    )
    db.add(memory)
    db.commit()
    db.refresh(memory)
    return memory


def get_recent_employee_memory(db: Any, employee_id: Any, limit: int = 20) -> list[EmployeeMemory]:
    return (
        db.query(EmployeeMemory)
        .filter(EmployeeMemory.employee_id == employee_id)
        .order_by(EmployeeMemory.created_at.desc())
        .limit(limit)
        .all()
    )


def store_memory(
    db: Any,
    workspace_id: Any,
    employee_id: Any,
    memory_type: str,
    content: dict[str, Any],
) -> AgentMemory:
    memory = AgentMemory(
        workspace_id=workspace_id,
        employee_id=employee_id,
        memory_type=(memory_type or "execution").strip() or "execution",
        content=content,
    )
    db.add(memory)
    db.commit()
    db.refresh(memory)
    return memory


def get_recent_agent_memory(db: Any, employee_id: Any, limit: int = 10) -> list[AgentMemory]:
    return (
        db.query(AgentMemory)
        .filter(AgentMemory.employee_id == employee_id)
        .order_by(AgentMemory.created_at.desc())
        .limit(limit)
        .all()
    )


def publish_shared_memory_event(
    db: Any,
    *,
    workspace_id: Any,
    sender_employee_id: Any,
    run_id: str,
    channel: str,
    event_type: str,
    payload: dict[str, Any],
) -> AgentMemory:
    def _json_safe(value: Any) -> Any:
        if isinstance(value, UUID):
            return str(value)
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        if isinstance(value, dict):
            return {str(key): _json_safe(item) for key, item in value.items()}
        if isinstance(value, list):
            return [_json_safe(item) for item in value]
        return value

    return store_memory(
        db,
        workspace_id=workspace_id,
        employee_id=sender_employee_id,
        memory_type="bus_event",
        content={
            "run_id": run_id,
            "channel": (channel or "workforce").strip() or "workforce",
            "event_type": (event_type or "event").strip() or "event",
            "payload": _json_safe(payload or {}),
        },
    )


def get_shared_memory_events(
    db: Any,
    *,
    workspace_id: Any,
    run_id: str,
    limit: int = 200,
) -> list[dict[str, Any]]:
    rows = (
        db.query(AgentMemory)
        .filter(
            AgentMemory.workspace_id == workspace_id,
            AgentMemory.memory_type == "bus_event",
        )
        .order_by(AgentMemory.created_at.asc())
        .limit(max(1, int(limit or 1)))
        .all()
    )
    events: list[dict[str, Any]] = []
    for row in rows:
        content = dict(row.content or {})
        if str(content.get("run_id") or "").strip() != str(run_id or "").strip():
            continue
        events.append(
            {
                "id": str(row.id),
                "workspace_id": str(row.workspace_id),
                "employee_id": str(row.employee_id),
                "memory_type": row.memory_type,
                "content": content,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
        )
    return events
