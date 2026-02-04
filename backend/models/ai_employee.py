import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, JSON, String
from sqlalchemy.dialects.postgresql import UUID

from database import Base


class AIEmployee(Base):
    __tablename__ = "ai_employees"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"))
    role = Column(String, nullable=False)
    system_prompt = Column(String, nullable=False)
    tools = Column(JSON, default=list)
    permissions = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
