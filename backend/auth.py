from __future__ import annotations

from contextvars import ContextVar
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

try:
    from dependencies import get_db
    from models.organization import Organization
    from models.user import User
    from models.workspace import Workspace
    from security import ALGORITHM, SECRET_KEY
except ImportError:
    from backend.dependencies import get_db
    from backend.models.organization import Organization
    from backend.models.user import User
    from backend.models.workspace import Workspace
    from backend.security import ALGORITHM, SECRET_KEY

bearer_scheme = HTTPBearer(auto_error=False)
_request_auth_context: ContextVar[Optional[Dict[str, Any]]] = ContextVar("request_auth_context", default=None)


def _unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_request_auth_context() -> Optional[Dict[str, Any]]:
    return _request_auth_context.get()


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    request: Request = None,
) -> Dict[str, Any]:
    if credentials is None or not credentials.credentials:
        raise _unauthorized("Missing bearer token")

    token = credentials.credentials.strip()
    if not token:
        raise _unauthorized("Missing bearer token")

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise _unauthorized("Invalid or expired token") from exc

    user_id_raw = payload.get("user_id")
    org_id_raw = payload.get("org_id")
    if not user_id_raw or not org_id_raw:
        raise _unauthorized("Invalid token claims")

    try:
        user_id = UUID(str(user_id_raw))
        org_id = UUID(str(org_id_raw))
    except (TypeError, ValueError) as exc:
        raise _unauthorized("Invalid token claims") from exc

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise _unauthorized("User not found")
    if user.org_id != org_id:
        raise _unauthorized("Token organization mismatch")

    org = db.query(Organization).filter(Organization.id == user.org_id).first()
    if not org:
        raise _unauthorized("Organization not found")

    workspace_id_raw = payload.get("workspace_id")
    if not workspace_id_raw and request is not None:
        workspace_header = (request.headers.get("x-workspace-id") or "").strip()
        if workspace_header:
            workspace_id_raw = workspace_header

    if not workspace_id_raw:
        fallback_workspace = (
            db.query(Workspace)
            .filter(
                Workspace.org_id == org_id,
                Workspace.status == "active",
            )
            .order_by(Workspace.created_at.asc())
            .first()
        )
        if fallback_workspace is None:
            fallback_workspace = (
                db.query(Workspace)
                .filter(Workspace.org_id == org_id)
                .order_by(Workspace.created_at.asc())
                .first()
            )
        if fallback_workspace is not None:
            workspace_id_raw = str(fallback_workspace.id)

    workspace_id: Optional[UUID] = None
    if workspace_id_raw:
        try:
            workspace_id = UUID(str(workspace_id_raw))
        except (TypeError, ValueError) as exc:
            raise _unauthorized("Invalid workspace claim") from exc

        workspace = (
            db.query(Workspace)
            .filter(
                Workspace.id == workspace_id,
                Workspace.org_id == org_id,
            )
            .first()
        )
        if workspace is None:
            raise _unauthorized("Workspace not found for organization")

    auth_context = {
        "user_id": str(user.id),
        "org_id": str(user.org_id),
        "role": user.role,
        "email": user.email,
        "workspace_id": str(workspace_id) if workspace_id else None,
    }
    _request_auth_context.set(auth_context)
    return auth_context


def get_current_org(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Organization:
    org_id_raw = auth.get("org_id")
    if not org_id_raw:
        raise _unauthorized("Organization context is missing")
    try:
        org_id = UUID(str(org_id_raw))
    except (TypeError, ValueError) as exc:
        raise _unauthorized("Invalid organization context") from exc

    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise _unauthorized("Organization not found")
    return org


def get_current_workspace(
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Optional[str]:
    workspace_id_raw = auth.get("workspace_id")
    if not workspace_id_raw:
        return None
    try:
        workspace_id = UUID(str(workspace_id_raw))
    except (TypeError, ValueError) as exc:
        raise _unauthorized("Invalid workspace context") from exc
    return str(workspace_id)
