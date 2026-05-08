import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class AIEmployee(Base):
    __tablename__ = "ai_employees"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True)
    name = Column(String, nullable=True)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"))
    role = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    system_prompt = Column(String, nullable=False)
    status = Column(String, default="draft", nullable=False)
    runtime_state = Column(String, default="idle", nullable=False)
    killed = Column(Boolean, default=False, nullable=False)
    health_actions = Column(Integer, nullable=False, default=0)
    health_waits = Column(Integer, nullable=False, default=0)
    health_failures = Column(Integer, nullable=False, default=0)
    last_action_at = Column(DateTime, nullable=True)
    current_focus = Column(String, nullable=True)
    tools = Column(JSON, default=list)
    permissions = Column(JSON, default=dict)
    personality = Column(String, nullable=True)
    department = Column(String, nullable=True)
    job_level = Column(String, nullable=True)
    role_template_id = Column(UUID(as_uuid=True), ForeignKey("role_templates.id"), nullable=True)
    training_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("employee_training_profiles.id"),
        nullable=True,
    )
    max_actions_per_hour = Column(Integer, nullable=False, default=20)
    max_artifacts_per_day = Column(Integer, nullable=False, default=50)
    action_window_start = Column(DateTime, nullable=True)
    action_count_window = Column(Integer, nullable=False, default=0)
    artifact_count_day = Column(Integer, nullable=False, default=0)
    artifact_count_day_date = Column(Date, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
