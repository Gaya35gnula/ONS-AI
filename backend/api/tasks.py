from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

try:
    from database import SessionLocal
    from models.task import Task
except ImportError:
    from backend.database import SessionLocal
    from backend.models.task import Task


router = APIRouter(prefix="/tasks", tags=["tasks"])


class TaskCreateRequest(BaseModel):
    workspace_id: UUID | None = None
    employee_id: UUID
    task_type: str
    payload: dict[str, Any] | None = None
    title: str
    description: str
    priority: str = "medium"


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    task = Task(
        workspace_id=payload.workspace_id,
        employee_id=payload.employee_id,
        task_type=payload.task_type,
        payload=payload.payload or {},
        title=payload.title,
        description=payload.description,
        status="pending",
        priority=payload.priority,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"task_id": str(task.id), "status": task.status}


@router.get("/")
def list_tasks(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    tasks = db.query(Task).order_by(Task.created_at.desc()).limit(100).all()
    return [
        {
            "id": str(task.id),
            "parent_task_id": str(task.parent_task_id) if task.parent_task_id else None,
            "task_type": task.task_type,
            "status": task.status,
        }
        for task in tasks
    ]
