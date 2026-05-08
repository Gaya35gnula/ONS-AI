import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, JSON, String
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class SafetyEvent(Base):
    __tablename__ = "safety_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False)
    event_type = Column(String, nullable=False)
    message = Column(String, nullable=False)
    metadata_store = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
