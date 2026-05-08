from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class AutonomyPolicy(Base):
    __tablename__ = "autonomy_policies"

    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), primary_key=True)
    mode = Column(String, nullable=False)
    max_actions_per_window = Column(Integer, nullable=True)
    requires_artifact = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
