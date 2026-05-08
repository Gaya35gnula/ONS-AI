from typing import Any
from uuid import UUID

from pydantic import BaseModel


class TaskCreateSchema(BaseModel):
    workspace_id: UUID | None = None
    employee_id: UUID
    task_type: str
    payload: dict[str, Any] = {}
    title: str
    description: str
    priority: str = "medium"


class TaskResponseSchema(BaseModel):
    id: UUID
    parent_task_id: UUID | None = None
    status: str
