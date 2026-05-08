"""
Tool Configuration Schemas
Pydantic schemas for tool configuration API
"""
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
from uuid import UUID


class ToolConfigurationBase(BaseModel):
    connector_type: str
    config_type: str
    config_data: Dict[str, Any]
    expires_at: Optional[datetime] = None


class ToolConfigurationCreate(ToolConfigurationBase):
    workspace_id: UUID
    connector_id: int


class ToolConfigurationResponse(ToolConfigurationBase):
    id: int
    workspace_id: UUID
    connector_id: int
    fetched_at: datetime
    created_at: datetime
    
    class Config:
        from_attributes = True


class ToolDefaultsBase(BaseModel):
    defaults: Dict[str, Any] = Field(..., description="Default settings for this tool")
    field_mappings: Optional[Dict[str, Any]] = Field(None, description="Field mappings for cross-tool workflows")
    auto_actions: Optional[List[Dict[str, Any]]] = Field(None, description="Automation rules")


class ToolDefaultsCreate(ToolDefaultsBase):
    workspace_id: UUID
    connector_id: int
    connector_type: str


class ToolDefaultsUpdate(BaseModel):
    defaults: Optional[Dict[str, Any]] = None
    field_mappings: Optional[Dict[str, Any]] = None
    auto_actions: Optional[List[Dict[str, Any]]] = None


class ToolDefaultsResponse(ToolDefaultsBase):
    id: int
    workspace_id: UUID
    connector_id: int
    connector_type: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ToolUsagePatternCreate(BaseModel):
    workspace_id: UUID
    employee_id: Optional[UUID] = None
    connector_type: str
    action_type: str
    context_data: Optional[Dict[str, Any]] = None
    used_config: Dict[str, Any]
    success: bool = True
    user_feedback: Optional[int] = Field(None, ge=1, le=5)


class ToolUsagePatternResponse(BaseModel):
    id: int
    workspace_id: UUID
    employee_id: Optional[UUID]
    connector_type: str
    action_type: str
    context_data: Optional[Dict[str, Any]]
    used_config: Dict[str, Any]
    success: bool
    user_feedback: Optional[int]
    created_at: datetime
    
    class Config:
        from_attributes = True


class WorkflowStep(BaseModel):
    tool: str = Field(..., description="Tool to use for this step (jira, slack, etc.)")
    action: str = Field(..., description="Action to perform (create_issue, send_message, etc.)")
    config: Dict[str, Any] = Field(..., description="Configuration for this step")
    condition: Optional[Dict[str, Any]] = Field(None, description="Optional condition to execute this step")


class CrossToolWorkflowBase(BaseModel):
    name: str
    description: Optional[str] = None
    trigger_tool: str
    trigger_event: str
    steps: List[WorkflowStep]
    enabled: bool = True


class CrossToolWorkflowCreate(CrossToolWorkflowBase):
    workspace_id: UUID


class CrossToolWorkflowUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    trigger_tool: Optional[str] = None
    trigger_event: Optional[str] = None
    steps: Optional[List[WorkflowStep]] = None
    enabled: Optional[bool] = None


class CrossToolWorkflowResponse(CrossToolWorkflowBase):
    id: int
    workspace_id: UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# Request/Response schemas for fetching tool configurations
class FetchConfigRequest(BaseModel):
    workspace_id: UUID
    force_refresh: bool = False


class JiraProjectConfig(BaseModel):
    """Jira-specific configuration"""
    key: str
    name: str
    issue_types: List[Dict[str, Any]]
    required_fields: Dict[str, List[str]]  # issue_type -> [field_names]
    priorities: List[Dict[str, str]]
    statuses: List[Dict[str, str]]


class SlackChannelConfig(BaseModel):
    """Slack-specific configuration"""
    id: str
    name: str
    is_private: bool
    is_archived: bool
    member_count: int


class NotionDatabaseConfig(BaseModel):
    """Notion-specific configuration"""
    id: str
    title: str
    properties: Dict[str, Any]
    parent: Dict[str, str]


class HubSpotPipelineConfig(BaseModel):
    """HubSpot-specific configuration"""
    id: str
    label: str
    stages: List[Dict[str, Any]]
    object_type: str  # deals, contacts, companies, tickets


class ToolConfigSummary(BaseModel):
    """Summary of all configurations for a tool"""
    connector_id: int
    connector_type: str
    connector_name: str
    has_defaults: bool
    configurations: Dict[str, Any]  # config_type -> count or summary
    last_fetched: Optional[datetime]
