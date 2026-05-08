import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, JSON, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class EmployeeToolPermission(Base):
    __tablename__ = "employee_tool_permissions"
    __table_args__ = (
        UniqueConstraint("employee_id", "connection_id", name="uq_employee_connection_permission"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id", ondelete="CASCADE"), nullable=False)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    connection_id = Column(UUID(as_uuid=True), ForeignKey("tool_connections.id", ondelete="CASCADE"), nullable=False)
    allowed_actions_json = Column(JSON, nullable=False, default=list)
    approval_required_actions_json = Column(JSON, nullable=False, default=list)
    blocked_actions_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
