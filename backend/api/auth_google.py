from __future__ import annotations

import os
from typing import Any, Dict
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from backend.security import create_access_token, hash_password
from backend.dependencies import get_db
from backend.models.organization import Organization
from backend.models.user import User
from backend.models.workspace import Workspace

router = APIRouter(tags=["auth"])

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"


def _google_creds() -> tuple[str, str, str]:
    client_id = os.getenv("GOOGLE_CLIENT_ID", "")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "")
    redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/auth/google/callback")
    if not client_id or not client_secret:
        raise HTTPException(status_code=501, detail="Google OAuth not configured")
    return client_id, client_secret, redirect_uri


@router.get("/auth/google")
def google_login() -> RedirectResponse:
    client_id, _, redirect_uri = _google_creds()
    params = urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "select_account",
    })
    return RedirectResponse(url=f"{GOOGLE_AUTH_URL}?{params}")


@router.get("/auth/google/callback")
async def google_callback(code: str, db: Session = Depends(get_db)) -> RedirectResponse:
    client_id, client_secret, redirect_uri = _google_creds()
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173")

    async with httpx.AsyncClient() as client:
        token_res = await client.post(GOOGLE_TOKEN_URL, data={
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        })

        if token_res.status_code != 200:
            return RedirectResponse(url=f"{frontend_url}/login?error=google_token_failed")

        tokens: Dict[str, Any] = token_res.json()
        access_token = tokens.get("access_token")

        userinfo_res = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )

    if userinfo_res.status_code != 200:
        return RedirectResponse(url=f"{frontend_url}/login?error=google_userinfo_failed")

    info: Dict[str, Any] = userinfo_res.json()
    email = info.get("email", "")
    full_name = info.get("name", "")

    if not email:
        return RedirectResponse(url=f"{frontend_url}/login?error=no_email")

    # Find or create user
    user = db.query(User).filter(User.email == email).first()
    if not user:
        org = Organization(name=full_name or email.split("@")[0])
        db.add(org)
        db.commit()
        db.refresh(org)

        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(os.urandom(32).hex()),
            org_id=org.id,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        workspace = Workspace(org_id=org.id, name=f"{org.name} Workspace", status="active")
        db.add(workspace)
        db.commit()
        db.refresh(workspace)
    else:
        workspace = db.query(Workspace).filter(Workspace.org_id == user.org_id).first()
        if not workspace:
            workspace = Workspace(org_id=user.org_id, name="Workspace", status="active")
            db.add(workspace)
            db.commit()
            db.refresh(workspace)

    jwt_token = create_access_token({
        "user_id": str(user.id),
        "org_id": str(user.org_id),
        "workspace_id": str(workspace.id),
    })

    return RedirectResponse(
        url=f"{frontend_url}/login?token={jwt_token}&workspace_id={workspace.id}"
    )
