import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import synonym

from backend.database import Base


class ToolExecutionLog(Base):
    __tablename__ = "tool_execution_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), nullable=False)
    employee_id = Column(UUID(as_uuid=True), nullable=True)
    task_id = Column(UUID(as_uuid=True), nullable=True)
    connection_id = Column(UUID(as_uuid=True), ForeignKey("tool_connections.id", ondelete="SET NULL"), nullable=True)
    tool_key = Column(String, nullable=True)
    action_name = Column(String, nullable=True)
    request_payload_json = Column(JSON, nullable=True)
    response_payload_json = Column(JSON, nullable=True)
    execution_status = Column(String, nullable=False, default="queued")
    status = synonym("execution_status")
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    approval_request_id = Column(UUID(as_uuid=True), ForeignKey("tool_approval_requests.id", ondelete="SET NULL"), nullable=True)
    tool_operation_id = Column(UUID(as_uuid=True), nullable=True)
    response_status = Column(Integer, nullable=True)
    response_time_ms = Column(Integer, nullable=True)
    success = Column(Boolean, nullable=False, default=False)
    error_message = Column(Text, nullable=True)
    error_category = Column(String, nullable=True)
    retry_count = Column(Integer, nullable=False, default=0)
    circuit_blocked = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ToolApprovalRequest(Base):
    __tablename__ = "tool_approval_requests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    task_id = Column(UUID(as_uuid=True), nullable=True)
    connection_id = Column(UUID(as_uuid=True), ForeignKey("tool_connections.id", ondelete="SET NULL"), nullable=True)
    tool_key = Column(String, nullable=True)
    action_name = Column(String, nullable=True)
    request_payload_json = Column(JSON, nullable=True)
    reason = Column(Text, nullable=True)
    tool_id = Column(UUID(as_uuid=True), ForeignKey("tool_definitions.id"), nullable=False)
    tool_name = Column(String, nullable=False)
    operation = Column(String, nullable=False)
    action_description = Column(Text, nullable=False)
    risk_level = Column(String, nullable=False, default="medium")
    parameters = Column(JSON, nullable=True)
    status = Column(String, default="pending", nullable=False)
    requested_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    decided_at = Column(DateTime)
    decided_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    decided_by_user_id = synonym("decided_by")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
