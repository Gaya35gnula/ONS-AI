import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, JSON, String
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class Trigger(Base):
    __tablename__ = "triggers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False)
    type = Column(String, nullable=False)
    condition = Column(String, nullable=False)
    task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id"), nullable=True)
    enabled = Column(Boolean, default=True, nullable=False)
    metadata_store = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class TriggerEvent(Base):
    __tablename__ = "trigger_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trigger_id = Column(UUID(as_uuid=True), ForeignKey("triggers.id"), nullable=False)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False)
    fired_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    fired_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    metadata_store = Column(JSON, default=dict)
