"""
Tool Configuration API
Endpoints for managing tool configurations, defaults, and workflows
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from uuid import UUID

from backend.dependencies import get_db
from backend.schemas.tool_config import (
    ToolConfigurationResponse,
    ToolDefaultsCreate,
    ToolDefaultsUpdate,
    ToolDefaultsResponse,
    ToolUsagePatternCreate,
    ToolUsagePatternResponse,
    CrossToolWorkflowCreate,
    CrossToolWorkflowUpdate,
    CrossToolWorkflowResponse,
    FetchConfigRequest,
    ToolConfigSummary
)
from backend.services.tool_config_service import ToolConfigService
from backend.models.tool_connection import ToolConnection

router = APIRouter(prefix="/tool-config", tags=["tool-config"])


@router.post("/fetch/{connector_id}", response_model=Dict[str, Any])
async def fetch_tool_configuration(
    connector_id: int,
    request: FetchConfigRequest,
    db: Session = Depends(get_db)
):
    """
    Tool configuration is managed through Nango.
    Connections are stored via /api/nango/save-connection after OAuth.
    """
    connection = db.query(ToolConnection).filter(ToolConnection.id == connector_id).first()
    if not connection:
        raise HTTPException(status_code=404, detail="Connection not found")
    if str(connection.workspace_id) != str(request.workspace_id):
        raise HTTPException(status_code=403, detail="Access denied")

    return {
        "connector_id": connector_id,
        "connector_type": getattr(connection, "connector_type", "unknown"),
        "configuration": {},
        "message": "Configuration is managed via Nango. Use /api/nango/connections to view active connections.",
    }


@router.get("/configurations/{connector_id}", response_model=List[ToolConfigurationResponse])
async def get_configurations(
    connector_id: int,
    workspace_id: UUID,
    db: Session = Depends(get_db)
):
    """Get all cached configurations for a connector"""
    connection = db.query(ToolConnection).filter(ToolConnection.id == connector_id).first()
    if not connection or str(connection.workspace_id) != str(workspace_id):
        raise HTTPException(status_code=404, detail="Connection not found")
    
    configs = ToolConfigService.get_all_configurations(db, connector_id)
    return configs


@router.get("/defaults/{connector_id}", response_model=ToolDefaultsResponse)
async def get_defaults(
    connector_id: int,
    workspace_id: UUID,
    db: Session = Depends(get_db)
):
    """Get default settings for a connector"""
    connection = db.query(ToolConnection).filter(ToolConnection.id == connector_id).first()
    if not connection or str(connection.workspace_id) != str(workspace_id):
        raise HTTPException(status_code=404, detail="Connection not found")
    
    defaults = ToolConfigService.get_defaults(db, connector_id)
    if not defaults:
        raise HTTPException(status_code=404, detail="No defaults configured")
    
    return defaults


@router.post("/defaults", response_model=ToolDefaultsResponse)
async def create_defaults(
    data: ToolDefaultsCreate,
    db: Session = Depends(get_db)
):
    """Create or update default settings for a connector"""
    workspace_id = data.workspace_id
    
    connection = db.query(ToolConnection).filter(ToolConnection.id == data.connector_id).first()
    if not connection or str(connection.workspace_id) != str(workspace_id):
        raise HTTPException(status_code=404, detail="Connection not found")
    
    defaults = ToolConfigService.save_defaults(
        db,
        data.workspace_id,
        data.connector_id,
        data.connector_type,
        data.defaults,
        data.field_mappings,
        data.auto_actions
    )
    
    return defaults


@router.patch("/defaults/{connector_id}", response_model=ToolDefaultsResponse)
async def update_defaults(
    connector_id: int,
    data: ToolDefaultsUpdate,
    workspace_id: UUID,
    db: Session = Depends(get_db)
):
    """Update specific fields in defaults"""
    connection = db.query(ToolConnection).filter(ToolConnection.id == connector_id).first()
    if not connection or str(connection.workspace_id) != str(workspace_id):
        raise HTTPException(status_code=404, detail="Connection not found")
    
    defaults = ToolConfigService.update_defaults(db, connector_id, data)
    if not defaults:
        raise HTTPException(status_code=404, detail="Defaults not found")
    
    return defaults


@router.get("/smart-defaults/{connector_id}", response_model=Dict[str, Any])
async def get_smart_defaults(
    connector_id: int,
    action_type: str,
    workspace_id: UUID,
    db: Session = Depends(get_db)
):
    """
    Get smart defaults by combining user config and learned patterns
    """
    connection = db.query(ToolConnection).filter(ToolConnection.id == connector_id).first()
    if not connection or str(connection.workspace_id) != str(workspace_id):
        raise HTTPException(status_code=404, detail="Connection not found")
    
    smart_defaults = ToolConfigService.get_smart_defaults(
        db, workspace_id, connector_id, action_type
    )
    
    return smart_defaults


@router.post("/usage-pattern", response_model=ToolUsagePatternResponse)
async def track_usage_pattern(
    data: ToolUsagePatternCreate,
    db: Session = Depends(get_db)
):
    """Track a tool usage pattern for learning"""
    workspace_id = data.workspace_id
    
    pattern = ToolConfigService.track_usage(
        db,
        data.workspace_id,
        data.connector_type,
        data.action_type,
        data.used_config,
        data.employee_id,
        data.context_data,
        data.success,
        data.user_feedback
    )
    
    return pattern


@router.post("/workflows", response_model=CrossToolWorkflowResponse)
async def create_workflow(
    data: CrossToolWorkflowCreate,
    db: Session = Depends(get_db)
):
    """Create a cross-tool workflow"""
    workspace_id = data.workspace_id
    
    workflow = ToolConfigService.create_workflow(
        db,
        data.workspace_id,
        data.name,
        data.trigger_tool,
        data.trigger_event,
        [step.dict() for step in data.steps],
        data.description,
        data.enabled
    )
    
    return workflow


@router.get("/workflows", response_model=List[CrossToolWorkflowResponse])
async def list_workflows(
    workspace_id: UUID,
    db: Session = Depends(get_db)
):
    """List all workflows for workspace"""
    from backend.models.tool_config import CrossToolWorkflow
    
    workflows = db.query(CrossToolWorkflow).filter(
        CrossToolWorkflow.workspace_id == workspace_id
    ).all()
    
    return workflows


@router.get("/summary/{connector_id}", response_model=ToolConfigSummary)
async def get_config_summary(
    connector_id: int,
    workspace_id: UUID,
    db: Session = Depends(get_db)
):
    """Get a summary of configurations for a connector"""
    connection = db.query(ToolConnection).filter(ToolConnection.id == connector_id).first()
    if not connection or str(connection.workspace_id) != str(workspace_id):
        raise HTTPException(status_code=404, detail="Connection not found")
    
    configs = ToolConfigService.get_all_configurations(db, connector_id)
    defaults = ToolConfigService.get_defaults(db, connector_id)
    
    config_summary = {}
    last_fetched = None
    
    for config in configs:
        config_summary[config.config_type] = {
            "count": len(config.config_data.get(config.config_type, [])),
            "expires_at": config.expires_at.isoformat() if config.expires_at else None
        }
        if not last_fetched or config.fetched_at > last_fetched:
            last_fetched = config.fetched_at
    
    return ToolConfigSummary(
        connector_id=connector_id,
        connector_type=connection.connector_type,
        connector_name=connection.connection_name,
        has_defaults=defaults is not None,
        configurations=config_summary,
        last_fetched=last_fetched
    )
