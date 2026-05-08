"""
Tool Configuration Models
SQLAlchemy models for tool configuration system
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
from backend.database import Base


class ToolConfiguration(Base):
    """
    Stores fetched configuration from integrated tools
    Example: Jira projects, Slack channels, Notion databases
    """
    __tablename__ = "tool_configurations"
    
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    connector_id = Column(Integer, ForeignKey("tool_connections.id", ondelete="CASCADE"), nullable=False)
    connector_type = Column(String(100), nullable=False)  # jira, slack, notion, etc.
    
    # Configuration metadata
    config_type = Column(String(100), nullable=False)  # 'projects', 'channels', 'databases', etc.
    config_data = Column(JSONB, nullable=False)  # Actual configuration from the tool
    
    # Cache management
    fetched_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True))
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ToolDefaults(Base):
    """
    User-configured default settings per workspace and tool
    Example: Default Jira project, default Slack channel for notifications
    """
    __tablename__ = "tool_defaults"
    
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    connector_id = Column(Integer, ForeignKey("tool_connections.id", ondelete="CASCADE"), nullable=False)
    connector_type = Column(String(100), nullable=False)
    
    # Default settings
    defaults = Column(JSONB, nullable=False)  # {"default_project": "PROJ", "default_issue_type": "Task"}
    
    # Field mappings for cross-tool workflows
    field_mappings = Column(JSONB)  # {"priority": {"high": "P1", "medium": "P2"}}
    
    # Automation rules
    auto_actions = Column(JSONB)  # [{"when": "issue_created", "then": "notify_slack"}]
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ToolUsagePattern(Base):
    """
    Learning system for employee behavior optimization
    Tracks what configurations worked well for different requests
    """
    __tablename__ = "tool_usage_patterns"
    
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    employee_id = Column(UUID(as_uuid=True))
    connector_type = Column(String(100), nullable=False)
    
    # Usage context
    action_type = Column(String(100), nullable=False)  # 'create_issue', 'send_message', etc.
    context_data = Column(JSONB)  # What was the user request?
    
    # Chosen configuration
    used_config = Column(JSONB, nullable=False)  # What values were actually used?
    
    # Success metrics
    success = Column(Boolean, default=True)
    user_feedback = Column(Integer)  # 1-5 rating if provided
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class CrossToolWorkflow(Base):
    """
    Define workflows that span multiple tools
    Example: When Jira issue created → Send Slack message → Create Notion page
    """
    __tablename__ = "cross_tool_workflows"
    
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    
    # Workflow definition
    name = Column(String(255), nullable=False)
    description = Column(Text)
    trigger_tool = Column(String(100), nullable=False)  # Which tool initiates
    trigger_event = Column(String(100), nullable=False)  # What event triggers it
    
    # Workflow steps
    steps = Column(JSONB, nullable=False)  # Array of steps
    
    # Status
    enabled = Column(Boolean, default=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
