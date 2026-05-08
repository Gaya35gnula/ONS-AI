from uuid import UUID

from pydantic import BaseModel


class EmployeeCreateSchema(BaseModel):
    workspace_id: UUID | None = None
    name: str | None = None
    training_profile_id: UUID | None = None
    role: str | None = None
    system_prompt: str | None = None


class EmployeeResponseSchema(BaseModel):
    id: UUID
    workspace_id: UUID | None = None
    name: str | None = None
    role: str
    training_profile_id: UUID | None = None
    status: str
