import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class EmployeeTeamMember(Base):
    __tablename__ = "employee_team_members"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id", ondelete="CASCADE"), nullable=False)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    member_name = Column(String, nullable=False)
    member_email = Column(String, nullable=True)
    member_job_title = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
