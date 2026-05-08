"""
📊 AUDIT LOGS API
Endpoints for retrieving audit logs and activity feeds

Provides:
- Full audit log retrieval with filters
- Recent activity feed for employees
- Compliance and debugging data
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.dependencies import get_db
from backend.services.audit_service import audit_service


router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("/logs")
def get_audit_logs(
    employee_id: Optional[str] = Query(None, description="Filter by employee ID"),
    action_type: Optional[str] = Query(None, description="Filter by action type (tool_execution, chat, auth, approval)"),
    status: Optional[str] = Query(None, description="Filter by status (success, failed)"),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of logs to return"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get audit logs for the current organization.
    
    Query Parameters:
    - employee_id: Filter by specific employee (optional)
    - action_type: Filter by action type (optional)
    - status: Filter by status (optional)
    - limit: Maximum number of logs (default: 100, max: 500)
    
    Returns:
        List of audit log entries with full details
    
    Examples:
        GET /api/audit/logs
        GET /api/audit/logs?employee_id=abc-123
        GET /api/audit/logs?action_type=tool_execution
        GET /api/audit/logs?status=failed
        GET /api/audit/logs?employee_id=abc-123&action_type=tool_execution&limit=50
    """
    org_id = auth["org_id"]
    user_id = auth["user_id"]
    
    try:
        logs = audit_service.get_logs(
            db=db,
            org_id=org_id,
            user_id=user_id,  # Only show logs for current user
            employee_id=employee_id,
            action_type=action_type,
            status=status,
            limit=limit,
        )
        
        return {
            "logs": [log.to_dict() for log in logs],
            "count": len(logs),
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve audit logs: {str(e)}")


@router.get("/activity/{employee_id}")
def get_employee_activity(
    employee_id: str,
    limit: int = Query(20, ge=1, le=100, description="Maximum number of activity entries"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get recent activity feed for a specific employee.
    
    This is optimized for displaying in the UI activity feed.
    
    Path Parameters:
    - employee_id: AI employee ID
    
    Query Parameters:
    - limit: Maximum number of entries (default: 20, max: 100)
    
    Returns:
        Recent activity entries for the employee
    
    Examples:
        GET /api/audit/activity/abc-123
        GET /api/audit/activity/abc-123?limit=50
    """
    org_id = auth["org_id"]
    
    try:
        logs = audit_service.get_recent_activity(
            db=db,
            org_id=org_id,
            employee_id=employee_id,
            limit=limit,
        )
        
        return {
            "activity": [log.to_dict() for log in logs],
            "count": len(logs),
            "employee_id": employee_id,
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve activity: {str(e)}")


@router.get("/stats")
def get_audit_stats(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get audit statistics for the current user.
    
    Returns:
        Statistics including:
        - Total actions
        - Success rate
        - Action type breakdown
        - Recent failures
    
    Examples:
        GET /api/audit/stats
    """
    org_id = auth["org_id"]
    user_id = auth["user_id"]
    
    try:
        # Get all logs for user
        all_logs = audit_service.get_logs(
            db=db,
            org_id=org_id,
            user_id=user_id,
            limit=500,
        )
        
        # Calculate statistics
        total_actions = len(all_logs)
        successful_actions = sum(1 for log in all_logs if log.status == "success")
        failed_actions = sum(1 for log in all_logs if log.status == "failed")
        
        success_rate = (successful_actions / total_actions * 100) if total_actions > 0 else 0
        
        # Action type breakdown
        action_types = {}
        for log in all_logs:
            action_type = log.action_type
            if action_type not in action_types:
                action_types[action_type] = 0
            action_types[action_type] += 1
        
        # Recent failures
        recent_failures = [
            log.to_dict()
            for log in all_logs
            if log.status == "failed"
        ][:10]  # Last 10 failures
        
        return {
            "total_actions": total_actions,
            "successful_actions": successful_actions,
            "failed_actions": failed_actions,
            "success_rate": round(success_rate, 2),
            "action_types": action_types,
            "recent_failures": recent_failures,
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve audit stats: {str(e)}")


@router.get("/graph/{employee_id}")
def get_execution_graph(
    employee_id: str,
    limit: int = Query(10, ge=1, le=50, description="Maximum number of nodes"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get execution graph for visualizing AI employee's recent actions.
    
    Returns a graph structure with nodes and edges showing the flow of execution.
    Each node represents an action (tool execution, decision, etc.) and edges
    show the sequence of operations.
    
    Path Parameters:
    - employee_id: AI employee ID
    
    Query Parameters:
    - limit: Maximum number of nodes (default: 10, max: 50)
    
    Returns:
        Graph structure with nodes and edges for visualization
        {
            "nodes": [
                {"id": "0", "type": "tool", "data": {...}, "position": {...}},
                {"id": "1", "type": "llm_decision", "data": {...}, "position": {...}}
            ],
            "edges": [
                {"id": "0-1", "source": "0", "target": "1", "animated": true}
            ],
            "count": 2
        }
    
    Examples:
        GET /api/audit/graph/abc-123
        GET /api/audit/graph/abc-123?limit=20
    """
    org_id = auth["org_id"]
    
    try:
        graph = audit_service.build_execution_graph(
            db=db,
            org_id=org_id,
            employee_id=employee_id,
            limit=limit,
        )
        
        return graph
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to build execution graph: {str(e)}")


@router.get("/employee-stats/{employee_id}")
def get_employee_stats(
    employee_id: str,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get comprehensive statistics for a specific AI employee.
    
    Returns metrics including:
    - Total actions executed
    - Success/failure rates
    - Most used tools
    - Action frequency over time
    - Performance metrics
    
    Path Parameters:
    - employee_id: AI employee ID
    
    Returns:
        Employee statistics and metrics
    
    Examples:
        GET /api/audit/employee-stats/abc-123
    """
    org_id = auth["org_id"]
    
    try:
        # Get all logs for this employee
        logs = audit_service.get_logs(
            db=db,
            org_id=org_id,
            employee_id=employee_id,
            limit=1000,
        )
        
        # Calculate statistics
        total_actions = len(logs)
        successful_actions = sum(1 for log in logs if log.status == "success")
        failed_actions = sum(1 for log in logs if log.status == "failed")
        
        success_rate = (successful_actions / total_actions * 100) if total_actions > 0 else 0
        
        # Tool usage breakdown
        tool_usage = {}
        for log in logs:
            if log.tool_name:
                if log.tool_name not in tool_usage:
                    tool_usage[log.tool_name] = {"count": 0, "success": 0, "failed": 0}
                tool_usage[log.tool_name]["count"] += 1
                if log.status == "success":
                    tool_usage[log.tool_name]["success"] += 1
                else:
                    tool_usage[log.tool_name]["failed"] += 1
        
        # Action type breakdown
        action_types = {}
        for log in logs:
            action_type = log.action_type
            if action_type not in action_types:
                action_types[action_type] = {"count": 0, "success": 0, "failed": 0}
            action_types[action_type]["count"] += 1
            if log.status == "success":
                action_types[action_type]["success"] += 1
            else:
                action_types[action_type]["failed"] += 1
        
        # Recent activity (last 24 hours)
        from datetime import datetime, timedelta
        now = datetime.utcnow()
        yesterday = now - timedelta(days=1)
        
        recent_logs = [log for log in logs if log.created_at and log.created_at >= yesterday]
        actions_last_24h = len(recent_logs)
        
        # Most common errors
        error_counts = {}
        for log in logs:
            if log.error:
                error_msg = log.error[:100]  # Truncate long errors
                if error_msg not in error_counts:
                    error_counts[error_msg] = 0
                error_counts[error_msg] += 1
        
        top_errors = sorted(error_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        
        return {
            "employee_id": employee_id,
            "total_actions": total_actions,
            "successful_actions": successful_actions,
            "failed_actions": failed_actions,
            "success_rate": round(success_rate, 2),
            "actions_last_24h": actions_last_24h,
            "tool_usage": tool_usage,
            "action_types": action_types,
            "top_errors": [{"error": err, "count": count} for err, count in top_errors],
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve employee stats: {str(e)}")
