from typing import Any
from uuid import UUID

from pydantic import BaseModel


class ArtifactResponseSchema(BaseModel):
    id: UUID
    task_id: UUID
    employee_id: UUID
    artifact_type: str
    content: dict[str, Any]
