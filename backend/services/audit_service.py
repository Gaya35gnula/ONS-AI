"""
📊 AUDIT SERVICE
Central logging service for tracking all system actions

This is the SINGLE source of truth for audit logging.
Every action in the system should call log_action().

Usage:
    from backend.services.audit_service import log_action
    
    # Tool execution
    log_action(
        db, org_id, user_id, employee_id,
        action_type="tool_execution",
        tool_name="jira",
        action_name="create_issue",
        input_data={"project": "PROJ", "summary": "Test"},
        output_data={"issue_key": "PROJ-123"},
        status="success"
    )
    
    # Failed action
    log_action(
        db, org_id, user_id, employee_id,
        action_type="tool_execution",
        tool_name="slack",
        action_name="send_message",
        input_data={"channel": "general"},
        status="failed",
        error="Channel not found"
    )
    
    # Login
    log_action(
        db, org_id, user_id, None,
        action_type="auth",
        action_name="login",
        status="success"
    )
"""
from typing import Dict, Any, Optional
from uuid import UUID
from sqlalchemy.orm import Session
from datetime import datetime

from backend.models.audit_log import AuditLog


def _to_uuid(val: Any) -> UUID:
    if isinstance(val, UUID):
        return val
    return UUID(str(val))


class AuditService:
    """
    Central audit logging service.
    
    This service provides a single interface for logging all actions
    across the system, enabling:
    - Complete audit trail
    - Debugging and troubleshooting
    - Activity feeds for users
    - Compliance and security monitoring
    - Analytics and insights
    """
    
    @staticmethod
    def log_action(
        db: Session,
        org_id: str,
        user_id: str,
        employee_id: Optional[str],
        action_type: str,
        tool_name: Optional[str] = None,
        action_name: Optional[str] = None,
        input_data: Optional[Dict[str, Any]] = None,
        output_data: Optional[Dict[str, Any]] = None,
        status: str = "success",
        error: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AuditLog:
        """
        Log an action to the audit trail.
        
        Args:
            db: Database session
            org_id: Organization ID
            user_id: User who performed the action
            employee_id: AI employee involved (NULL for system actions like login)
            action_type: Type of action (tool_execution, chat, login, approval, rag_query)
            tool_name: Tool used (jira, slack, notion, gdrive, etc.)
            action_name: Specific action (create_issue, send_message, search, etc.)
            input_data: Input parameters as dict
            output_data: Output result as dict
            status: Action status (success, failed, pending)
            error: Error message if status=failed
            metadata: Additional context (execution_time, ip_address, etc.)
            
        Returns:
            AuditLog: Created audit log entry
            
        Examples:
            # Tool execution success
            log_action(
                db, org_id, user_id, employee_id,
                action_type="tool_execution",
                tool_name="jira",
                action_name="create_issue",
                input_data={"project": "PROJ", "summary": "Test issue"},
                output_data={"issue_key": "PROJ-123", "status": "created"},
                status="success",
                metadata={"execution_time_ms": 234}
            )
            
            # Tool execution failure
            log_action(
                db, org_id, user_id, employee_id,
                action_type="tool_execution",
                tool_name="slack",
                action_name="send_message",
                input_data={"channel": "general", "text": "Hello"},
                status="failed",
                error="Invalid authentication token"
            )
            
            # Chat message
            log_action(
                db, org_id, user_id, employee_id,
                action_type="chat",
                input_data={"query": "What's the status of PROJ-123?"},
                output_data={"response": "Issue PROJ-123 is in progress"}
            )
            
            # Login
            log_action(
                db, org_id, user_id, None,
                action_type="auth",
                action_name="login",
                status="success",
                metadata={"ip_address": "192.168.1.1"}
            )
            
            # Approval decision
            log_action(
                db, org_id, user_id, employee_id,
                action_type="approval",
                tool_name="jira",
                action_name="create_issue",
                metadata={"decision": "approved", "approval_id": "abc123"}
            )
        """
        # Create audit log entry
        log = AuditLog(
            org_id=org_id,
            user_id=user_id,
            employee_id=employee_id,
            action_type=action_type,
            tool_name=tool_name,
            action_name=action_name,
            input=input_data or {},
            output=output_data or {},
            status=status,
            error=error,
            metadata_store=metadata or {},
        )
        
        # Save to database
        try:
            db.add(log)
            db.commit()
            db.refresh(log)
            return log
        except Exception as e:
            db.rollback()
            print(f"❌ Failed to log audit action: {e}")
            raise
    
    @staticmethod
    def get_logs(
        db: Session,
        org_id: str,
        user_id: Optional[str] = None,
        employee_id: Optional[str] = None,
        action_type: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> list[AuditLog]:
        """
        Retrieve audit logs with optional filters.
        
        Args:
            db: Database session
            org_id: Organization ID (required)
            user_id: Filter by user (optional)
            employee_id: Filter by employee (optional)
            action_type: Filter by action type (optional)
            status: Filter by status (optional)
            limit: Maximum number of logs to return (default: 100)
            
        Returns:
            List of AuditLog entries, ordered by created_at DESC
        """
        query = db.query(AuditLog).filter(AuditLog.org_id == _to_uuid(org_id))
        
        if user_id:
            query = query.filter(AuditLog.user_id == _to_uuid(user_id))
        
        if employee_id:
            query = query.filter(AuditLog.employee_id == _to_uuid(employee_id))
        
        if action_type:
            query = query.filter(AuditLog.action_type == action_type)
        
        if status:
            query = query.filter(AuditLog.status == status)
        
        logs = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
        
        return logs
    
    @staticmethod
    def get_recent_activity(
        db: Session,
        org_id: str,
        employee_id: str,
        limit: int = 20,
    ) -> list[AuditLog]:
        """
        Get recent activity for a specific employee (for activity feed in UI).
        
        Args:
            db: Database session
            org_id: Organization ID
            employee_id: AI employee ID
            limit: Maximum number of entries (default: 20)
            
        Returns:
            List of recent AuditLog entries for the employee
        """
        logs = (
            db.query(AuditLog)
            .filter(
                AuditLog.org_id == _to_uuid(org_id),
                AuditLog.employee_id == _to_uuid(employee_id),
            )
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
            .all()
        )
        
        return logs
    
    @staticmethod
    def build_execution_graph(
        db: Session,
        org_id: str,
        employee_id: str,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """
        Build execution graph from recent audit logs.
        
        Transforms audit logs into a visual graph structure for frontend visualization.
        Each log becomes a node in the graph, connected sequentially.
        
        Args:
            db: Database session
            org_id: Organization ID
            employee_id: AI employee ID
            limit: Maximum number of logs to include (default: 10)
            
        Returns:
            Dictionary with nodes and edges for graph visualization
            {
                "nodes": [
                    {"id": "0", "type": "user_query", "label": "User Query", "status": "success", ...},
                    {"id": "1", "type": "llm_decision", "label": "AI Decision", "status": "success", ...},
                    {"id": "2", "type": "tool_execution", "label": "Jira", "status": "success", ...}
                ],
                "edges": [
                    {"id": "0-1", "source": "0", "target": "1"},
                    {"id": "1-2", "source": "1", "target": "2"}
                ]
            }
        """
        # Get recent logs
        logs = (
            db.query(AuditLog)
            .filter(
                AuditLog.org_id == _to_uuid(org_id),
                AuditLog.employee_id == _to_uuid(employee_id),
            )
            .order_by(AuditLog.created_at.asc())
            .limit(limit)
            .all()
        )
        
        nodes = []
        edges = []
        
        for i, log in enumerate(logs):
            # Determine node type based on action_type
            node_type = log.action_type
            if log.action_type == "tool_execution":
                node_type = "tool"
            elif log.action_type == "chat":
                node_type = "llm_decision"
            elif log.action_type == "approval":
                node_type = "approval"
            
            # Create label
            label = log.action_name or log.action_type
            if log.tool_name:
                label = f"{log.tool_name}.{label}"
            
            # Create node
            node = {
                "id": str(i),
                "type": node_type,
                "data": {
                    "label": label,
                    "status": log.status,
                    "tool_name": log.tool_name,
                    "action_name": log.action_name,
                    "input": log.input,
                    "output": log.output,
                    "error": log.error,
                    "created_at": log.created_at.isoformat() if log.created_at else None,
                },
                "position": {"x": 50, "y": i * 100},  # Vertical layout
            }
            nodes.append(node)
            
            # Create edge to previous node
            if i > 0:
                edge = {
                    "id": f"{i-1}-{i}",
                    "source": str(i-1),
                    "target": str(i),
                    "animated": log.status == "success",
                }
                edges.append(edge)
        
        return {
            "nodes": nodes,
            "edges": edges,
            "count": len(nodes),
        }


# Global instance
audit_service = AuditService()


# Convenience function for direct import
def log_action(
    db: Session,
    org_id: str,
    user_id: str,
    employee_id: Optional[str],
    action_type: str,
    tool_name: Optional[str] = None,
    action_name: Optional[str] = None,
    input_data: Optional[Dict[str, Any]] = None,
    output_data: Optional[Dict[str, Any]] = None,
    status: str = "success",
    error: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    """
    Convenience function for logging actions.
    Delegates to AuditService.log_action().
    """
    return audit_service.log_action(
        db=db,
        org_id=org_id,
        user_id=user_id,
        employee_id=employee_id,
        action_type=action_type,
        tool_name=tool_name,
        action_name=action_name,
        input_data=input_data,
        output_data=output_data,
        status=status,
        error=error,
        metadata=metadata,
    )
