import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class VoiceInteractionLog(Base):
    __tablename__ = "voice_interaction_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False)
    initiated_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    session_id = Column(UUID(as_uuid=True), default=uuid.uuid4, nullable=False)
    interaction_type = Column(String, nullable=False, default="transcription")
    task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id"))
    workflow_run_id = Column(UUID(as_uuid=True), ForeignKey("workflow_runs.id"))
    input_transcript = Column(Text)
    output_transcript = Column(Text)
    output_audio_mime_type = Column(String)
    output_audio_data_uri = Column(Text)
    status = Column(String, default="completed", nullable=False)
    metadata_store = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
