from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

try:
    from database import SessionLocal
    from services.memory_service import get_recent_employee_memory, store_employee_memory
except ImportError:
    from backend.database import SessionLocal
    from backend.services.memory_service import get_recent_employee_memory, store_employee_memory


router = APIRouter(prefix="/memory", tags=["memory"])


class MemoryCreateRequest(BaseModel):
    employee_id: UUID
    task_id: UUID | None = None
    memory_type: str = "observation"
    content: dict[str, Any]


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_memory(payload: MemoryCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    memory = store_employee_memory(
        db,
        employee_id=payload.employee_id,
        task_id=payload.task_id,
        memory_type=payload.memory_type,
        content=payload.content,
    )
    return {"memory_id": str(memory.id)}


@router.get("/{employee_id}")
def list_memory(employee_id: UUID, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    memories = get_recent_employee_memory(db, employee_id=employee_id)
    return [
        {
            "id": str(memory.id),
            "task_id": str(memory.task_id) if memory.task_id else None,
            "memory_type": memory.memory_type,
            "content": memory.content,
        }
        for memory in memories
    ]
