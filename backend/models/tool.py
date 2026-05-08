import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from backend.database import Base


class ToolRegistry(Base):
    __tablename__ = "tool_registry"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    version = Column(String, nullable=False)
    type = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    base_url = Column(String, nullable=False, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    operations = relationship("ToolOperation", back_populates="tool")


class ToolDefinition(Base):
    __tablename__ = "tool_definitions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False, unique=True)
    description = Column(String, nullable=False)
    allowed_operations = Column(JSON, default=list)
    blocked_operations = Column(JSON, default=list)
    risk_level = Column(String, nullable=False)
    approval_required = Column(Boolean, default=False)
    executor_key = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class EmployeeToolAssignment(Base):
    __tablename__ = "employee_tool_assignments"
    __table_args__ = (UniqueConstraint("employee_id", "tool_id", name="uq_employee_tool"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    tool_id = Column(UUID(as_uuid=True), ForeignKey("tool_definitions.id"), nullable=False)
    assigned_at = Column(DateTime, default=datetime.utcnow)


class ToolOperation(Base):
    __tablename__ = "tool_operations"
    __table_args__ = (UniqueConstraint("tool_id", "operation_name", name="uq_tool_operation"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tool_id = Column(UUID(as_uuid=True), ForeignKey("tool_registry.id", ondelete="CASCADE"), nullable=False)
    operation_name = Column(String, nullable=False)
    input_schema = Column(JSON, nullable=False, default=dict)
    output_schema = Column(JSON, nullable=False, default=dict)
    risk_level = Column(String, nullable=False)
    requires_approval = Column(Boolean, nullable=False, default=False)
    retry_safe = Column(Boolean, nullable=False, default=False)
    endpoint_path = Column(String, nullable=False, default="")
    http_method = Column(String, nullable=False, default="POST")
    created_at = Column(DateTime, default=datetime.utcnow)

    tool = relationship("ToolRegistry", back_populates="operations")


class EmployeeToolSkill(Base):
    __tablename__ = "employee_tool_skills"
    __table_args__ = (UniqueConstraint("employee_id", "tool_operation_id", name="uq_employee_tool_operation"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    tool_operation_id = Column(UUID(as_uuid=True), ForeignKey("tool_operations.id"), nullable=False)
    enabled = Column(Boolean, nullable=False, default=True)
    approval_required_override = Column(Boolean, nullable=True)
    max_actions_per_day = Column(Integer, nullable=True)
    notes = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
