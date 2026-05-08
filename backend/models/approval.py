"""
🔒 APPROVAL MODEL
Approval system for high-risk actions
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from backend.database import Base


class Approval(Base):
    """
    Approval model for action approval system
    
    Flow:
    1. High-risk action detected → Create approval
    2. User approves/rejects
    3. If approved → Execute action
    4. Save execution result
    """
    __tablename__ = "approvals"

    # Primary key
    id = Column(String(36), primary_key=True)
    
    # User and employee context
    user_id = Column(String(255), nullable=False, index=True)
    employee_id = Column(UUID, ForeignKey("ai_employees.id", ondelete="CASCADE"), nullable=False, index=True)
    org_id = Column(String(255), nullable=True)
    workspace_id = Column(String(255), nullable=True)
    
    # Action details
    tool = Column(String(255), nullable=False)
    params = Column(JSONB, nullable=False, default={})
    risk_level = Column(String(50), nullable=False, default="low")
    
    # Multi-step context
    is_multi_step = Column(Boolean, default=False)
    plan = Column(JSONB, nullable=True)
    step_number = Column(Integer, nullable=True)
    
    # Approval status
    status = Column(String(50), nullable=False, default="pending", index=True)
    
    # Approval decision
    approved_by = Column(String(255), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    
    # Execution results
    executed = Column(Boolean, default=False)
    execution_result = Column(JSONB, nullable=True)
    execution_error = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert approval to dictionary"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "employee_id": str(self.employee_id),
            "org_id": self.org_id,
            "workspace_id": self.workspace_id,
            "tool": self.tool,
            "params": self.params,
            "risk_level": self.risk_level,
            "is_multi_step": self.is_multi_step,
            "plan": self.plan,
            "step_number": self.step_number,
            "status": self.status,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at.isoformat() if self.approved_at else None,
            "rejection_reason": self.rejection_reason,
            "executed": self.executed,
            "execution_result": self.execution_result,
            "execution_error": self.execution_error,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

