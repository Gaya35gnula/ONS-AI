from __future__ import annotations

import secrets
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.security import hash_password
from backend.dependencies import get_db
from backend.models.organization import Organization
from backend.models.user import User
from backend.models.workspace import Workspace

router = APIRouter(prefix="/api/settings", tags=["settings"])


class WorkspaceUpdateRequest(BaseModel):
    workspace_name: Optional[str] = None
    org_name: Optional[str] = None
    industry: Optional[str] = None
    timezone: Optional[str] = None


class MemberInviteRequest(BaseModel):
    email: str
    role: str = "member"


def _ensure_api_keys_table(db: Session) -> None:
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS api_keys (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id UUID NOT NULL,
            name TEXT NOT NULL,
            key_hash TEXT NOT NULL,
            key_prefix TEXT NOT NULL,
            created_at TIMESTAMP NOT NULL DEFAULT NOW(),
            revoked_at TIMESTAMP
        )
    """))


@router.get("")
def get_settings(
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    org_id = auth["org_id"]
    workspace_id = auth.get("workspace_id")

    org = db.query(Organization).filter(Organization.id == org_id).first()
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first() if workspace_id else None

    return {
        "org_name": org.name if org else "",
        "workspace_name": (workspace.name if workspace else "") or (org.workspace_name if org else ""),
        "industry": org.industry if org else None,
        "timezone": org.timezone if org else None,
        "employee_count": org.employee_count if org else None,
    }


@router.patch("/workspace")
def update_workspace(
    payload: WorkspaceUpdateRequest,
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    org_id = auth["org_id"]
    workspace_id = auth.get("workspace_id")

    org = db.query(Organization).filter(Organization.id == org_id).first()
    if org:
        if payload.org_name:
            org.name = payload.org_name
        if payload.industry is not None:
            org.industry = payload.industry
        if payload.timezone is not None:
            org.timezone = payload.timezone
        if payload.workspace_name:
            org.workspace_name = payload.workspace_name

    if workspace_id and payload.workspace_name:
        workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if workspace:
            workspace.name = payload.workspace_name

    db.commit()
    return {"success": True}


@router.get("/members")
def list_members(
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    org_id = auth["org_id"]
    members = db.query(User).filter(User.org_id == org_id).all()
    return {
        "members": [
            {
                "id": str(m.id),
                "email": m.email,
                "full_name": m.full_name,
                "role": m.role,
                "joined_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in members
        ]
    }


@router.post("/members/invite")
def invite_member(
    payload: MemberInviteRequest,
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    org_id = auth["org_id"]

    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="User with this email already exists")

    # Create user with random password (they'll reset it)
    temp_password = secrets.token_urlsafe(16)
    user = User(
        email=payload.email,
        full_name=None,
        password_hash=hash_password(temp_password),
        org_id=org_id,
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "success": True,
        "user_id": str(user.id),
        "email": user.email,
        "message": "User created. They should set their password on first login.",
    }


@router.get("/api-keys")
def list_api_keys(
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    org_id = auth["org_id"]
    _ensure_api_keys_table(db)
    rows = db.execute(
        text("SELECT id, name, key_prefix, created_at, revoked_at FROM api_keys WHERE org_id = :org_id ORDER BY created_at DESC"),
        {"org_id": org_id},
    ).mappings().all()
    return {
        "api_keys": [
            {
                "id": str(r["id"]),
                "name": r["name"],
                "key_prefix": r["key_prefix"],
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
                "revoked": r["revoked_at"] is not None,
            }
            for r in rows
        ]
    }


@router.post("/api-keys")
def create_api_key(
    name: str = Body(...),
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    org_id = auth["org_id"]
    _ensure_api_keys_table(db)

    raw_key = f"ons_{secrets.token_urlsafe(32)}"
    prefix = raw_key[:12]

    db.execute(
        text("INSERT INTO api_keys (org_id, name, key_hash, key_prefix) VALUES (:org_id, :name, :key_hash, :key_prefix)"),
        {"org_id": org_id, "name": name, "key_hash": hash_password(raw_key), "key_prefix": prefix},
    )
    db.commit()

    return {"success": True, "key": raw_key, "prefix": prefix, "name": name}


@router.delete("/api-keys/{key_id}")
def revoke_api_key(
    key_id: str,
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    org_id = auth["org_id"]
    _ensure_api_keys_table(db)

    result = db.execute(
        text("UPDATE api_keys SET revoked_at = NOW() WHERE id = :id AND org_id = :org_id AND revoked_at IS NULL"),
        {"id": key_id, "org_id": org_id},
    )
    db.commit()

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="API key not found")

    return {"success": True}
