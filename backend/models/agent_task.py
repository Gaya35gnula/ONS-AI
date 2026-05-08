import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, String
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class AgentTask(Base):
    __tablename__ = "agent_tasks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id", ondelete="CASCADE"), nullable=False)

    title = Column(String, nullable=False)
    input_text = Column(String, nullable=False)

    schedule = Column(String, nullable=False, default="once")
    interval_seconds = Column(Integer, nullable=True)
    trigger_connector = Column(String, nullable=True)
    trigger_config = Column(JSON, nullable=False, default=dict)

    status = Column(String, nullable=False, default="active")
    runtime_state = Column(JSON, nullable=False, default=dict)

    last_run_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
