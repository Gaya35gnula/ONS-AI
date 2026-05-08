import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


WORKFLOW_STATUS_ENABLED = "enabled"
WORKFLOW_STATUS_DISABLED = "disabled"
WORKFLOW_STATUSES = {WORKFLOW_STATUS_ENABLED, WORKFLOW_STATUS_DISABLED}

WORKFLOW_STEP_TYPES = {"THINK", "ASK", "TOOL", "DRAFT", "STOP"}

RUN_STATUS_PENDING = "pending"
RUN_STATUS_RUNNING = "running"
RUN_STATUS_PAUSED = "paused"
RUN_STATUS_COMPLETED = "completed"
RUN_STATUS_STOPPED = "stopped"
RUN_STATUS_CANCELLED = "cancelled"
RUN_STATUSES = {
    RUN_STATUS_PENDING,
    RUN_STATUS_RUNNING,
    RUN_STATUS_PAUSED,
    RUN_STATUS_COMPLETED,
    RUN_STATUS_STOPPED,
    RUN_STATUS_CANCELLED,
}

LOG_STATUS_PENDING = "pending"
LOG_STATUS_COMPLETED = "completed"
LOG_STATUS_WAITING = "waiting"
LOG_STATUS_ABORTED = "aborted"
LOG_STATUSES = {
    LOG_STATUS_PENDING,
    LOG_STATUS_COMPLETED,
    LOG_STATUS_WAITING,
    LOG_STATUS_ABORTED,
}


class Workflow(Base):
    __tablename__ = "workflows"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    steps = Column(JSON, nullable=False, default=list)
    status = Column(String, nullable=False, default=WORKFLOW_STATUS_ENABLED)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id"), nullable=False)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False)
    status = Column(String, nullable=False, default=RUN_STATUS_PENDING)
    current_step_index = Column(Integer, nullable=False, default=0)
    waiting_reason = Column(String)
    pending_approval_id = Column(UUID(as_uuid=True), ForeignKey("tool_approval_requests.id"))
    active_log_id = Column(UUID(as_uuid=True), ForeignKey("workflow_run_logs.id"))
    last_error = Column(Text)
    run_label = Column(String)
    metadata_store = Column(JSON, default=dict)
    created_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    resumed_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime)


class WorkflowRunLog(Base):
    __tablename__ = "workflow_run_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_run_id = Column(UUID(as_uuid=True), ForeignKey("workflow_runs.id"), nullable=False)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id"), nullable=False)
    step_index = Column(Integer, nullable=False)
    step_type = Column(String, nullable=False)
    status = Column(String, nullable=False, default=LOG_STATUS_PENDING)
    input_payload = Column(JSON, nullable=False, default=dict)
    output_payload = Column(JSON, nullable=False, default=dict)
    approval_request_id = Column(UUID(as_uuid=True), ForeignKey("tool_approval_requests.id"))
    draft_id = Column(UUID(as_uuid=True), ForeignKey("drafts.id"))
    tool_execution_id = Column(UUID(as_uuid=True), ForeignKey("tool_execution_logs.id"))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
