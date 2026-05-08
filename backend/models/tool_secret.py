import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import synonym

from backend.database import Base


class ToolSecret(Base):
    __tablename__ = "tool_secrets"
    __table_args__ = (UniqueConstraint("connection_id", "secret_key", name="uq_tool_secret"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True)
    tool_connection_id = Column("connection_id", UUID(as_uuid=True), ForeignKey("tool_connections.id", ondelete="CASCADE"), nullable=False)
    connection_id = synonym("tool_connection_id")
    secret_key = Column(String, nullable=False)
    encrypted_value = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
