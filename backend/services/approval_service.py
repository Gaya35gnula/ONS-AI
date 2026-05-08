"""
🔒 APPROVAL SERVICE
Handles approval creation, approval/rejection, and execution
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.models.approval import Approval
from backend.models.ai_employee import AIEmployee
from backend.services.tool_registry import TOOL_REGISTRY
from backend.services.universal_tool_executor import universal_tool_executor
from backend.services.audit_service import log_action


class ApprovalService:
    """Service for managing action approvals"""
    
    def requires_approval(self, tool_name: str) -> bool:
        """
        Check if a tool requires approval based on risk level
        
        Args:
            tool_name: Tool name (e.g., "jira.create_issue")
            
        Returns:
            True if tool requires approval (high or critical risk)
        """
        tool_def = TOOL_REGISTRY.get(tool_name)
        if not tool_def:
            # Unknown tool → require approval for safety
            return True
        
        risk_level = tool_def.get("risk", "low")
        return risk_level in ["high", "critical"]
    
    def get_risk_level(self, tool_name: str) -> str:
        """Get risk level for a tool"""
        tool_def = TOOL_REGISTRY.get(tool_name)
        if not tool_def:
            return "unknown"
        return tool_def.get("risk", "low")
    
    def create_approval(
        self,
        db: Session,
        user_id: str,
        employee_id: str,
        tool: str,
        params: Dict[str, Any],
        org_id: Optional[str] = None,
        workspace_id: Optional[str] = None,
        is_multi_step: bool = False,
        plan: Optional[Dict[str, Any]] = None,
        step_number: Optional[int] = None,
    ) -> Approval:
        """
        Create a new approval request
        
        Args:
            db: Database session
            user_id: User ID
            employee_id: Employee ID
            tool: Tool name
            params: Tool parameters
            org_id: Organization ID
            workspace_id: Workspace ID
            is_multi_step: Is this part of a multi-step plan
            plan: Full plan if multi-step
            step_number: Step number if multi-step
            
        Returns:
            Created approval object
        """
        approval = Approval(
            id=str(uuid.uuid4()),
            user_id=user_id,
            employee_id=employee_id,
            org_id=org_id,
            workspace_id=workspace_id,
            tool=tool,
            params=params,
            risk_level=self.get_risk_level(tool),
            is_multi_step=is_multi_step,
            plan=plan,
            step_number=step_number,
            status="pending",
            executed=False,
        )
        
        db.add(approval)
        db.commit()
        db.refresh(approval)
        
        return approval
    
    def approve_action(
        self,
        db: Session,
        approval_id: str,
        approved_by: str,
    ) -> Approval:
        """
        Approve an action
        
        Args:
            db: Database session
            approval_id: Approval ID
            approved_by: User ID who approved
            
        Returns:
            Updated approval object
        """
        approval = db.query(Approval).filter(Approval.id == approval_id).first()
        if not approval:
            raise ValueError(f"Approval {approval_id} not found")
        
        if approval.status != "pending":
            raise ValueError(f"Approval {approval_id} is already {approval.status}")
        
        approval.status = "approved"
        approval.approved_by = approved_by
        approval.approved_at = datetime.utcnow()
        
        db.commit()
        db.refresh(approval)
        
        return approval
    
    def reject_action(
        self,
        db: Session,
        approval_id: str,
        rejected_by: str,
        reason: Optional[str] = None,
    ) -> Approval:
        """
        Reject an action
        
        Args:
            db: Database session
            approval_id: Approval ID
            rejected_by: User ID who rejected
            reason: Reason for rejection
            
        Returns:
            Updated approval object
        """
        approval = db.query(Approval).filter(Approval.id == approval_id).first()
        if not approval:
            raise ValueError(f"Approval {approval_id} not found")
        
        if approval.status != "pending":
            raise ValueError(f"Approval {approval_id} is already {approval.status}")
        
        approval.status = "rejected"
        approval.approved_by = rejected_by
        approval.approved_at = datetime.utcnow()
        approval.rejection_reason = reason
        
        db.commit()
        db.refresh(approval)
        
        return approval
    
    def execute_approved_action(
        self,
        db: Session,
        approval_id: str,
        connection: Any,
    ) -> Dict[str, Any]:
        """
        Execute an approved action
        
        Args:
            db: Database session
            approval_id: Approval ID
            connection: Tool connection object
            
        Returns:
            Execution result
        """
        approval = db.query(Approval).filter(Approval.id == approval_id).first()
        if not approval:
            raise ValueError(f"Approval {approval_id} not found")
        
        if approval.status != "approved":
            raise ValueError(f"Approval {approval_id} is not approved (status: {approval.status})")
        
        if approval.executed:
            raise ValueError(f"Approval {approval_id} has already been executed")
        
        # Get employee
        employee = db.query(AIEmployee).filter(AIEmployee.id == approval.employee_id).first()
        if not employee:
            raise ValueError(f"Employee {approval.employee_id} not found")
        
        try:
            # Execute tool
            result, summary = universal_tool_executor.execute(
                tool_name=approval.tool,
                params=approval.params,
                connection=connection,
                db=db,
                employee=employee,
            )
            
            # Save execution result
            approval.executed = True
            approval.execution_result = result if isinstance(result, dict) else {"result": result}
            approval.execution_error = None
            
            db.commit()
            db.refresh(approval)
            
            # 📊 AUDIT LOG: Record approved action execution
            try:
                log_action(
                    db=db,
                    org_id=approval.org_id,
                    user_id=approval.user_id,
                    employee_id=approval.employee_id,
                    action_type="approval",
                    tool_name=approval.tool.split(".")[0] if "." in approval.tool else approval.tool,
                    action_name=approval.tool.split(".")[1] if "." in approval.tool else approval.tool,
                    input_data=approval.params,
                    output_data=result if isinstance(result, dict) else {"summary": summary},
                    status="success",
                    metadata={"approval_id": approval.id, "decision": "approved", "approved_by": approval.approved_by},
                )
            except Exception as log_error:
                print(f"⚠️ Failed to log approval execution audit: {log_error}")
            
            return {
                "success": True,
                "result": result,
                "summary": summary,
            }
        
        except Exception as e:
            # Save execution error
            approval.executed = True
            approval.execution_error = str(e)
            
            db.commit()
            
            # 📊 AUDIT LOG: Record failed approval execution
            try:
                log_action(
                    db=db,
                    org_id=approval.org_id,
                    user_id=approval.user_id,
                    employee_id=approval.employee_id,
                    action_type="approval",
                    tool_name=approval.tool.split(".")[0] if "." in approval.tool else approval.tool,
                    action_name=approval.tool.split(".")[1] if "." in approval.tool else approval.tool,
                    input_data=approval.params,
                    status="failed",
                    error=str(e),
                    metadata={"approval_id": approval.id, "decision": "approved"},
                )
            except Exception as log_error:
                print(f"⚠️ Failed to log failed approval execution audit: {log_error}")
            db.refresh(approval)
            
            return {
                "success": False,
                "error": str(e),
            }
    
    def get_pending_approvals(
        self,
        db: Session,
        user_id: Optional[str] = None,
        employee_id: Optional[str] = None,
    ) -> List[Approval]:
        """
        Get pending approvals
        
        Args:
            db: Database session
            user_id: Filter by user ID (optional)
            employee_id: Filter by employee ID (optional)
            
        Returns:
            List of pending approvals
        """
        query = db.query(Approval).filter(Approval.status == "pending")
        
        if user_id:
            query = query.filter(Approval.user_id == user_id)
        
        if employee_id:
            query = query.filter(Approval.employee_id == employee_id)
        
        return query.order_by(Approval.created_at.desc()).all()
    
    def get_approval(self, db: Session, approval_id: str) -> Optional[Approval]:
        """Get approval by ID"""
        return db.query(Approval).filter(Approval.id == approval_id).first()


# Global instance
approval_service = ApprovalService()
