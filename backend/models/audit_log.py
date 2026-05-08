"""
📊 AUDIT LOG MODEL
Production-grade audit trail for all system actions

Tracks:
- Tool executions (Jira, Slack, Notion, etc.)
- Agent conversations
- User authentication
- Approval decisions
- RAG queries
- Any action that needs auditing

Schema:
- org_id, user_id, employee_id: Who performed the action
- action_type: What category of action
- tool_name, action_name: Specific action details
- input, output: What was sent and received
- status, error: Did it succeed or fail
- metadata_store: Additional context
- created_at: When it happened
"""
import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, String, Text, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB

from backend.database import Base


class AuditLog(Base):
    """
    Audit log entry for tracking all system actions.
    
    This provides:
    - Complete audit trail for compliance
    - Debugging capability for AI actions
    - Activity feed for users
    - Analytics and insights
    - Security monitoring
    """
    __tablename__ = "audit_logs"
    
    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Identity - who performed the action
    org_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    employee_id = Column(UUID(as_uuid=True), nullable=True, index=True)  # NULL for system actions
    
    # Action details - what happened
    action_type = Column(String(50), nullable=False, index=True)  # tool_execution, chat, login, approval, rag_query
    tool_name = Column(String(100), nullable=True)                # jira, slack, notion, gdrive
    action_name = Column(String(100), nullable=True)              # create_issue, send_message, search
    
    # Data - input and output
    input = Column(JSONB, nullable=True)   # Input parameters
    output = Column(JSONB, nullable=True)  # Result data
    
    # Status - did it succeed
    status = Column(String(20), nullable=False, default="success", index=True)  # success, failed, pending
    error = Column(Text, nullable=True)  # Error message if status=failed
    
    # Additional context
    metadata_store = Column(JSONB, default=dict, nullable=True)  # execution_time, ip_address, etc.
    
    # Timestamp
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    
    # Composite index for common queries
    __table_args__ = (
        Index('idx_audit_logs_org_user_created', 'org_id', 'user_id', 'created_at'),
    )
    
    def to_dict(self):
        """Convert to dictionary for API responses."""
        return {
            "id": str(self.id),
            "org_id": str(self.org_id),
            "user_id": str(self.user_id),
            "employee_id": str(self.employee_id) if self.employee_id else None,
            "action_type": self.action_type,
            "tool_name": self.tool_name,
            "action_name": self.action_name,
            "input": self.input,
            "output": self.output,
            "status": self.status,
            "error": self.error,
            "metadata": self.metadata_store,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
