import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    workspace_name = Column(String, nullable=True)
    employee_count = Column(Integer, nullable=True)
    industry = Column(String, nullable=True)
    timezone = Column(String, nullable=True)
    stripe_customer_id = Column(String, nullable=True)
    subscription_status = Column(String, nullable=True, default="free")
    plan = Column(String, nullable=True, default="free")
    created_at = Column(DateTime, default=datetime.utcnow)
