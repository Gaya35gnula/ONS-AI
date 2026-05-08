import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class Draft(Base):
    __tablename__ = "drafts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False)
    task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id"))
    approval_request_id = Column(UUID(as_uuid=True), ForeignKey("tool_approval_requests.id"))
    draft_type = Column(String, nullable=False)
    title = Column(String)
    content = Column(Text, nullable=False)
    status = Column(String, nullable=False, default="draft")
    trigger = Column(String, nullable=False, default="manual_request")
    metadata_store = Column(JSON)
    created_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    reviewed_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    review_notes = Column(Text)
    requested_feedback = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    reviewed_at = Column(DateTime)
