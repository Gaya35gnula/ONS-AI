import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.sql import func

from backend.database import Base


class EmployeeMemory(Base):
    __tablename__ = "employee_memory"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id", ondelete="CASCADE"), nullable=False)
    task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    memory_type = Column(String, nullable=False, default="observation")
    content = Column(JSONB, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
