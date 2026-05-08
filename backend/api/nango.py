from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict, List

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.dependencies import get_db
from backend.services.nango_service import nango_service


router = APIRouter(prefix="/api/nango", tags=["nango"])


def _ensure_connections_table(db: Session) -> None:
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS connections (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                user_id TEXT NOT NULL,
                org_id TEXT,
                tool TEXT NOT NULL,
                connection_id TEXT NOT NULL,
                provider_config_key TEXT,
                cloud_id TEXT,
                metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
                UNIQUE (user_id, tool)
            )
            """
        )
    )


@router.get("/debug/key-status")
def nango_key_status() -> Dict[str, Any]:
    loaded = nango_service.key_loaded()
    return {
        "nango_key_loaded": loaded,
        "nango_base_url": nango_service.base_url,
    }


@router.post("/session-token")
def create_session_token(
    payload: Dict[str, Any] = Body(default_factory=dict),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    import os
    user_id = str(auth.get("user_id") or "unknown")
    org_id = str(auth.get("org_id") or "unknown")
    raw = os.getenv("NANGO_ALLOWED_INTEGRATIONS", "")
    all_integrations = [i.strip() for i in raw.split(",") if i.strip()]
    requested = payload.get("allowedIntegrations") or payload.get("allowed_integrations") or []
    allowed_integrations = [i for i in requested if i in all_integrations] if requested else all_integrations

    try:
        session_payload = nango_service.create_connect_session(
            user_id=user_id,
            org_id=org_id,
            allowed_integrations=allowed_integrations,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to create Nango session token: {exc}") from exc

    # Extract token from Nango's nested response for frontend compatibility
    data = session_payload.get("data", {})
    return {
        "sessionToken": data.get("token"),
        "token": data.get("token"),
        "connect_link": data.get("connect_link"),
        "expires_at": data.get("expires_at"),
    }


@router.post("/webhook")
def nango_webhook(
    payload: Dict[str, Any] = Body(default_factory=dict),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    event_type = str(payload.get("type") or "").strip().lower()
    success = bool(payload.get("success"))

    if event_type == "auth" and success:
        tags = payload.get("tags") if isinstance(payload.get("tags"), dict) else {}
        user_id = str(tags.get("end_user_id") or "").strip()
        org_id = str(tags.get("organization_id") or "").strip() or None
        tool = str(
            payload.get("providerConfigKey")
            or payload.get("provider_config_key")
            or payload.get("integration")
            or payload.get("provider")
            or ""
        ).strip().lower()
        connection_id = str(payload.get("connectionId") or payload.get("connection_id") or "").strip()

        if user_id and tool and connection_id:
            # Fetch Jira cloudId if this is a Jira connection
            cloud_id = None
            if tool == "jira":
                try:
                    connection_details = nango_service.get_connection_details(connection_id=connection_id)
                    connection_config = connection_details.get("connection_config") or {}
                    cloud_id = connection_config.get("cloudId") or connection_config.get("cloud_id")
                except Exception:
                    pass  # cloudId is optional, continue without it

            _ensure_connections_table(db)
            db.execute(
                text(
                    """
                    INSERT INTO connections (
                        user_id,
                        org_id,
                        tool,
                        connection_id,
                        provider_config_key,
                        cloud_id,
                        metadata_json,
                        created_at,
                        updated_at
                    )
                    VALUES (
                        :user_id,
                        :org_id,
                        :tool,
                        :connection_id,
                        :provider_config_key,
                        :cloud_id,
                        CAST(:metadata_json AS jsonb),
                        :created_at,
                        :updated_at
                    )
                    ON CONFLICT (user_id, tool)
                    DO UPDATE SET
                        connection_id = EXCLUDED.connection_id,
                        org_id = EXCLUDED.org_id,
                        provider_config_key = EXCLUDED.provider_config_key,
                        cloud_id = EXCLUDED.cloud_id,
                        metadata_json = EXCLUDED.metadata_json,
                        updated_at = EXCLUDED.updated_at
                    """
                ),
                {
                    "user_id": user_id,
                    "org_id": org_id,
                    "tool": tool,
                    "connection_id": connection_id,
                    "provider_config_key": str(payload.get("providerConfigKey") or "").strip() or None,
                    "cloud_id": cloud_id,
                    "metadata_json": json.dumps(payload),
                    "created_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow(),
                },
            )
            db.commit()

    return {"status": "ok"}


@router.get("/connections")
def list_connections(
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    user_id = auth["user_id"]
    _ensure_connections_table(db)
    rows = db.execute(
        text(
            """
            SELECT user_id, org_id, tool, connection_id, provider_config_key, cloud_id, updated_at
            FROM connections
            WHERE user_id = :user_id
            ORDER BY updated_at DESC
            """
        ),
        {"user_id": user_id},
    ).mappings().all()
    
    connections = {}
    for row in rows:
        tool = row.get("tool")
        connections[tool] = {
            "connectionId": row.get("connection_id"),
            "providerConfigKey": row.get("provider_config_key") or tool,
            "cloudId": row.get("cloud_id"),
            "status": "connected",
            "connectedAt": row.get("updated_at").isoformat() if row.get("updated_at") else None
        }
    
    return {"connections": connections}


@router.post("/save-connection")
def save_connection(
    payload: Dict[str, Any] = Body(default_factory=dict),
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """Save a tool connection from frontend after successful OAuth."""
    user_id = auth["user_id"]
    org_id = auth["org_id"]
    
    tool = str(payload.get("tool") or "").strip().lower()
    connection_id = str(payload.get("connectionId") or payload.get("connection_id") or "").strip()
    provider_config_key = str(payload.get("providerConfigKey") or payload.get("provider_config_key") or tool).strip()
    
    if not tool or not connection_id:
        raise HTTPException(status_code=400, detail="tool and connectionId are required")
    
    # Fetch cloudId for Jira connections
    cloud_id = None
    if tool == "jira":
        try:
            connection_details = nango_service.get_connection_details(connection_id=connection_id)
            connection_config = connection_details.get("connection_config") or {}
            cloud_id = connection_config.get("cloudId") or connection_config.get("cloud_id")
        except Exception:
            pass
    
    _ensure_connections_table(db)
    db.execute(
        text(
            """
            INSERT INTO connections (
                user_id,
                org_id,
                tool,
                connection_id,
                provider_config_key,
                cloud_id,
                metadata_json,
                created_at,
                updated_at
            )
            VALUES (
                :user_id,
                :org_id,
                :tool,
                :connection_id,
                :provider_config_key,
                :cloud_id,
                CAST(:metadata_json AS jsonb),
                :created_at,
                :updated_at
            )
            ON CONFLICT (user_id, tool)
            DO UPDATE SET
                connection_id = EXCLUDED.connection_id,
                org_id = EXCLUDED.org_id,
                provider_config_key = EXCLUDED.provider_config_key,
                cloud_id = EXCLUDED.cloud_id,
                metadata_json = EXCLUDED.metadata_json,
                updated_at = EXCLUDED.updated_at
            """
        ),
        {
            "user_id": user_id,
            "org_id": org_id,
            "tool": tool,
            "connection_id": connection_id,
            "provider_config_key": provider_config_key,
            "cloud_id": cloud_id,
            "metadata_json": json.dumps(payload),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        },
    )
    db.commit()
    
    return {
        "success": True,
        "tool": tool,
        "connectionId": connection_id,
        "cloudId": cloud_id
    }


@router.delete("/delete-connection")
def delete_connection(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Delete a tool connection for the user.
    """
    user_id = auth["user_id"]
    
    tool = str(payload.get("tool") or "").strip().lower()
    if not tool:
        raise HTTPException(status_code=400, detail="tool is required")
    
    _ensure_connections_table(db)
    
    result = db.execute(
        text("DELETE FROM connections WHERE user_id = :user_id AND tool = :tool"),
        {"user_id": user_id, "tool": tool}
    )
    db.commit()
    
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Connection not found")
    
    return {
        "success": True,
        "tool": tool,
        "message": "Connection deleted successfully"
    }


@router.post("/execute/jira/search")
def execute_jira_search(
    jql: str = Body(default="ORDER BY created DESC"),
    max_results: int = Body(default=5),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Test endpoint: Execute Jira issue search via Nango proxy."""
    user_id = "test_user_1"
    _ensure_connections_table(db)
    
    connection = db.execute(
        text("SELECT connection_id, cloud_id FROM connections WHERE user_id = :user_id AND tool = 'jira' LIMIT 1"),
        {"user_id": user_id},
    ).mappings().first()
    
    if not connection:
        raise HTTPException(status_code=404, detail="No Jira connection found for test user")
    
    connection_id = connection["connection_id"]
    cloud_id = connection["cloud_id"]
    
    if not cloud_id:
        raise HTTPException(status_code=400, detail="Jira connection missing cloudId")
    
    try:
        result = nango_service.execute_proxy_request(
            connection_id=connection_id,
            provider="jira",
            endpoint="/rest/api/3/search",
            method="GET",
            params={"jql": jql, "maxResults": max_results},
            cloud_id=cloud_id,
        )
        return {"success": True, "data": result}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Jira proxy request failed: {exc}") from exc


@router.post("/execute/jira/create-issue")
def execute_jira_create_issue(
    project_key: str = Body(...),
    summary: str = Body(...),
    description: str = Body(default=""),
    issue_type: str = Body(default="Task"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Test endpoint: Create Jira issue via Nango proxy."""
    user_id = "test_user_1"
    _ensure_connections_table(db)
    
    connection = db.execute(
        text("SELECT connection_id, cloud_id FROM connections WHERE user_id = :user_id AND tool = 'jira' LIMIT 1"),
        {"user_id": user_id},
    ).mappings().first()
    
    if not connection:
        raise HTTPException(status_code=404, detail="No Jira connection found for test user")
    
    connection_id = connection["connection_id"]
    cloud_id = connection["cloud_id"]
    
    if not cloud_id:
        raise HTTPException(status_code=400, detail="Jira connection missing cloudId")
    
    try:
        result = nango_service.execute_proxy_request(
            connection_id=connection_id,
            provider="jira",
            endpoint="/rest/api/3/issue",
            method="POST",
            json_body={
                "fields": {
                    "project": {"key": project_key},
                    "summary": summary,
                    "description": {
                        "type": "doc",
                        "version": 1,
                        "content": [
                            {"type": "paragraph", "content": [{"type": "text", "text": description}]}
                        ],
                    },
                    "issuetype": {"name": issue_type},
                }
            },
            cloud_id=cloud_id,
        )
        return {"success": True, "data": result}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Jira proxy request failed: {exc}") from exc
