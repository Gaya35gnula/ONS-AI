import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.sql import func

from backend.database import Base


class EmployeeDelegation(Base):
    __tablename__ = "employee_delegations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=True)
    parent_task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id"), nullable=True)
    requesting_employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=True)
    target_employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=True)
    request_type = Column(String, nullable=True)
    payload = Column(JSONB, nullable=True)
    status = Column(String, nullable=False, default="pending")
    created_at = Column(DateTime, server_default=func.now())
