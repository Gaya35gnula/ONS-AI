from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class TaskDecision(Base):
    __tablename__ = "task_decisions"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id"), nullable=False)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False)
    decision_type = Column(String(50), nullable=False)
    reason = Column(Text, nullable=False)
    confidence = Column(String(20), nullable=False, default="medium")
    decided_at = Column(DateTime, default=datetime.utcnow, nullable=False)
