import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class ToolConnection(Base):
    __tablename__ = "tool_connections"
    __table_args__ = (
        UniqueConstraint("workspace_id", "tool_catalog_id", "connection_name", name="uq_workspace_tool_connection"),
        UniqueConstraint("workspace_id", "tool_id", "connection_name", name="uq_tool_connection_legacy"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    tool_catalog_id = Column(UUID(as_uuid=True), ForeignKey("tool_catalog.id", ondelete="CASCADE"), nullable=True)
    tool_id = Column(UUID(as_uuid=True), ForeignKey("tool_registry.id", ondelete="CASCADE"), nullable=True)
    connection_name = Column(String, nullable=False)
    status = Column(String, nullable=False, default="pending")
    created_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    external_account_id = Column(String, nullable=True)
    external_account_name = Column(String, nullable=True)
    metadata_json = Column(JSON, nullable=True)
    last_tested_at = Column(DateTime, nullable=True)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
