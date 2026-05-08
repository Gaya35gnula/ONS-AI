from uuid import UUID

from pydantic import BaseModel


class TrainingProfileCreateSchema(BaseModel):
    workspace_id: UUID
    name: str
    role: str
    instructions: str | None = None
    autonomy_level: str | None = None


class TrainingKnowledgeCreateSchema(BaseModel):
    title: str
    content: str


class TrainingToolSkillCreateSchema(BaseModel):
    tool_id: UUID | None = None
    allowed_operations: list[str]
