from __future__ import annotations

from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ToolResponseSchema(BaseModel):
    id: UUID
    name: str
    type: str
    version: str
    description: str
    base_url: str


class ToolOperationResponseSchema(BaseModel):
    id: UUID
    tool_id: UUID
    operation_name: str
    risk_level: str
    requires_approval: bool
    retry_safe: bool
    http_method: str
    endpoint_path: str


class ConnectorConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    redirect_uri: Optional[str] = None
    state: Optional[str] = None


class ConnectorConnectCallbackRequest(BaseModel):
    workspace_id: UUID
    connection_id: UUID
    payload: Dict[str, Any] = Field(default_factory=dict)


class ConnectorTestRequest(BaseModel):
    workspace_id: UUID
    tool_operation_id: UUID


class ConnectorRevokeRequest(BaseModel):
    workspace_id: UUID
    connection_id: UUID


class ConnectorExecuteRequest(BaseModel):
    workspace_id: UUID
    employee_id: UUID
    tool_operation_id: UUID
    parameters: Dict[str, Any] = Field(default_factory=dict)
    justification: Optional[str] = None


class ConnectorApprovalDecisionRequest(BaseModel):
    workspace_id: UUID
    decision: str
    notes: Optional[str] = None


class ToolConnectStartRequest(BaseModel):
    workspace_id: UUID
    tool_key: str
    connection_name: str
    redirect_uri: Optional[str] = None
    state: Optional[str] = None


class ToolConnectCallbackRequest(BaseModel):
    workspace_id: UUID
    connection_id: UUID
    payload: Dict[str, Any] = Field(default_factory=dict)


class ToolConnectionActionRequest(BaseModel):
    workspace_id: UUID


class EmployeeToolPermissionUpsertRequest(BaseModel):
    workspace_id: UUID
    employee_id: UUID
    connection_id: UUID
    allowed_actions: list[str] = Field(default_factory=list)
    approval_required_actions: list[str] = Field(default_factory=list)
    blocked_actions: list[str] = Field(default_factory=list)


class ToolActionExecuteRequest(BaseModel):
    workspace_id: UUID
    employee_id: UUID
    connection_id: UUID
    action_name: str
    params: Dict[str, Any] = Field(default_factory=dict)
    task_id: Optional[UUID] = None
    reason: Optional[str] = None


class SlackConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    redirect_uri: Optional[str] = None


class GDriveConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    redirect_uri: Optional[str] = None

class TeamsConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    redirect_uri: Optional[str] = None


class OutlookMailConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    redirect_uri: Optional[str] = None


class NotionConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    redirect_uri: Optional[str] = None


class ConfluenceConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    redirect_uri: Optional[str] = None


class HubSpotConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    redirect_uri: Optional[str] = None


class SalesforceConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    redirect_uri: Optional[str] = None


class ZendeskConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    subdomain: str
    redirect_uri: Optional[str] = None


class JiraConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    base_url: str
    email: str
    api_token: str


class PostgresConnectStartRequest(BaseModel):
    workspace_id: UUID
    connection_name: str
    host: str
    port: int = 5432
    database_name: str
    username: str
    password: str
    ssl_mode: Optional[str] = None
    default_schema: Optional[str] = None


class EmployeeConnectionAssignRequest(BaseModel):
    workspace_id: UUID
    connection_id: UUID


class EmployeeConnectionPermissionRequest(BaseModel):
    workspace_id: UUID
    allowed_actions: list[str] = Field(default_factory=list)
    approval_required_actions: list[str] = Field(default_factory=list)
    blocked_actions: list[str] = Field(default_factory=list)


class EmployeeConnectionExecuteRequest(BaseModel):
    workspace_id: UUID
    action_name: str
    params: Dict[str, Any] = Field(default_factory=dict)
    task_id: Optional[UUID] = None
    reason: Optional[str] = None


class EmployeeToolDecisionRequest(BaseModel):
    workspace_id: UUID
    user_input: str = Field(min_length=1)
    task_id: Optional[UUID] = None
    reason: Optional[str] = None


class EmployeeToolPlanRequest(BaseModel):
    workspace_id: UUID
    user_input: str = Field(min_length=1)
    task_id: Optional[UUID] = None
    reason: Optional[str] = None
    max_steps: int = Field(default=6, ge=1, le=10)
