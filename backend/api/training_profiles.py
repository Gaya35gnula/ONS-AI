import uuid
from typing import Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

try:
    from auth import get_current_user
    from database import SessionLocal
    from models.employee_training_profile import EmployeeTrainingProfile
    from models.training_knowledge import TrainingKnowledge
    from models.training_tool_skill import TrainingToolSkill
    from models.workspace import Workspace
    from tenancy import current_org_id, current_workspace_id, require_training_profile_access, require_workspace_access
except ImportError:
    from backend.auth import get_current_user
    from backend.database import SessionLocal
    from backend.models.employee_training_profile import EmployeeTrainingProfile
    from backend.models.training_knowledge import TrainingKnowledge
    from backend.models.training_tool_skill import TrainingToolSkill
    from backend.models.workspace import Workspace
    from backend.tenancy import (
        current_org_id,
        current_workspace_id,
        require_training_profile_access,
        require_workspace_access,
    )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

router = APIRouter(prefix="/training-profiles", tags=["training"])


class TrainingProfileCreateRequest(BaseModel):
    workspace_id: UUID
    name: str = Field(min_length=1)
    role: str = Field(min_length=1)
    instructions: Optional[str] = None
    autonomy_level: Optional[str] = None


class TrainingProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    instructions: Optional[str] = None
    autonomy_level: Optional[str] = None


class TrainingKnowledgeCreateRequest(BaseModel):
    title: str = Field(min_length=1)
    content: str = Field(min_length=1)


class TrainingToolSkillCreateRequest(BaseModel):
    tool_id: Optional[UUID] = None
    allowed_operations: list[str]


def _serialize_profile(profile: EmployeeTrainingProfile) -> dict[str, Any]:
    return {
        "id": str(profile.id),
        "workspace_id": str(profile.workspace_id),
        "name": profile.name,
        "role": profile.role,
        "instructions": profile.instructions,
        "autonomy_level": profile.autonomy_level,
        "created_at": profile.created_at.isoformat() if profile.created_at else None,
    }


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_training_profile(
    data: TrainingProfileCreateRequest,
    auth: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    require_workspace_access(db, auth, data.workspace_id)

    profile = EmployeeTrainingProfile(
        id=uuid.uuid4(),
        workspace_id=data.workspace_id,
        name=data.name,
        role=data.role,
        instructions=data.instructions,
        autonomy_level=data.autonomy_level,
    )

    db.add(profile)
    db.commit()
    db.refresh(profile)

    return {"training_profile_id": str(profile.id)}


@router.get("")
@router.get("/")
def list_all_training_profiles(
    auth: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    org_id = current_org_id(auth)
    workspace_scope = current_workspace_id(auth)

    profiles = (
        db.query(EmployeeTrainingProfile)
        .join(Workspace, EmployeeTrainingProfile.workspace_id == Workspace.id)
        .filter(Workspace.org_id == org_id)
        .order_by(EmployeeTrainingProfile.created_at.desc())
        .all()
    )
    if workspace_scope:
        profiles = [profile for profile in profiles if profile.workspace_id == workspace_scope]

    return [_serialize_profile(profile) for profile in profiles]


@router.get("/{workspace_id}")
def list_training_profiles(
    workspace_id: UUID,
    auth: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    require_workspace_access(db, auth, workspace_id)

    profiles = (
        db.query(EmployeeTrainingProfile)
        .filter(EmployeeTrainingProfile.workspace_id == workspace_id)
        .order_by(EmployeeTrainingProfile.created_at.desc())
        .all()
    )
    return [_serialize_profile(profile) for profile in profiles]


@router.put("/{profile_id}")
def update_training_profile(
    profile_id: UUID,
    data: TrainingProfileUpdateRequest,
    auth: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = require_training_profile_access(db, auth, profile_id)

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return _serialize_profile(profile)


@router.post("/{profile_id}/knowledge", status_code=status.HTTP_201_CREATED)
def add_knowledge(
    profile_id: UUID,
    data: TrainingKnowledgeCreateRequest,
    auth: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    profile = require_training_profile_access(db, auth, profile_id)

    knowledge = TrainingKnowledge(
        training_profile_id=profile_id,
        title=data.title,
        content=data.content,
    )

    db.add(knowledge)
    db.commit()

    return {"status": "knowledge added"}


@router.post("/{profile_id}/tool-skills", status_code=status.HTTP_201_CREATED)
def add_tool_skill(
    profile_id: UUID,
    data: TrainingToolSkillCreateRequest,
    auth: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    profile = require_training_profile_access(db, auth, profile_id)

    skill = TrainingToolSkill(
        training_profile_id=profile_id,
        tool_id=data.tool_id,
        allowed_operations=data.allowed_operations,
    )

    db.add(skill)
    db.commit()

    return {"status": "tool skill added"}


@router.delete("/{profile_id}")
def delete_training_profile(
    profile_id: UUID,
    auth: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    profile = require_training_profile_access(db, auth, profile_id)

    db.delete(profile)
    db.commit()

    return {"status": "deleted"}
