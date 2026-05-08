"""
💬 CONVERSATION MODEL
Stores conversation history between users and AI employees

This enables:
- Context-aware responses
- Multi-turn conversations
- Conversation replay
- Audit trail
- Entity tracking and resolution
"""
import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String, Text, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB

from backend.database import Base


class Conversation(Base):
    __tablename__ = "conversations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("ai_employees.id"), nullable=False, index=True)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False, index=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True)
    
    role = Column(String(20), nullable=False)  # "user", "ai", "tool", "system"
    content = Column(Text, nullable=False)
    
    # Optional metadata
    tool_name = Column(String(100), nullable=True)  # If role="tool", which tool was used
    confidence = Column(String(10), nullable=True)  # Confidence score if role="ai"
    metadata_store = Column("metadata", JSONB, default={}, nullable=True)  # 🧠 Structured entity tracking
    
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    
    # Composite index for fast history queries
    __table_args__ = (
        Index('idx_conversation_lookup', 'user_id', 'employee_id', 'created_at'),
    )
