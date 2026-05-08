"""
Metrics API - Dashboard metrics and analytics
"""
from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
from datetime import datetime, timedelta
from uuid import UUID
from typing import Optional

from backend.dependencies import get_db
from backend.models.ai_employee import AIEmployee
from backend.models.task import Task

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/dashboard")
async def get_dashboard_metrics(
    x_workspace_id: Optional[str] = Header(None, alias="X-Workspace-ID"),
    db: Session = Depends(get_db)
):
    """
    Get real-time metrics for dashboard control center
    """
    if not x_workspace_id:
        return {
            "totalEmployees": 0,
            "activeEmployees": 0,
            "runningTasks": 0,
            "creditsLeft": 10000,
            "tasksCompleted": 0,
            "toolExecutions": 0
        }
    
    try:
        workspace_id = UUID(x_workspace_id)
    except (ValueError, AttributeError):
        return {
            "totalEmployees": 0,
            "activeEmployees": 0,
            "runningTasks": 0,
            "creditsLeft": 10000,
            "tasksCompleted": 0,
            "toolExecutions": 0
        }
    
    # Total employees
    total_employees = db.query(func.count(AIEmployee.id)).filter(
        AIEmployee.workspace_id == workspace_id
    ).scalar() or 0
    
    # Active employees (runtime_state != 'idle' and not killed)
    active_employees = db.query(func.count(AIEmployee.id)).filter(
        and_(
            AIEmployee.workspace_id == workspace_id,
            AIEmployee.runtime_state != 'idle',
            AIEmployee.killed == False
        )
    ).scalar() or 0
    
    # Running tasks
    running_tasks = db.query(func.count(Task.id)).filter(
        and_(
            Task.workspace_id == workspace_id,
            Task.status.in_(['pending', 'planning', 'running', 'working'])
        )
    ).scalar() or 0
    
    # Tasks completed (last 7 days)
    seven_days_ago = datetime.utcnow() - timedelta(days=7)
    tasks_completed = db.query(func.count(Task.id)).filter(
        and_(
            Task.workspace_id == workspace_id,
            Task.status == 'completed',
            Task.updated_at >= seven_days_ago
        )
    ).scalar() or 0
    
    # Tool executions (last 24 hours) - from execution_logs if available
    # For now, return 0 - will implement when execution_logs table exists
    tool_executions = 0
    
    # Credits left - placeholder, implement based on billing system
    credits_left = 10000
    
    return {
        "totalEmployees": total_employees,
        "activeEmployees": active_employees,
        "runningTasks": running_tasks,
        "creditsLeft": credits_left,
        "tasksCompleted": tasks_completed,
        "toolExecutions": tool_executions
    }


@router.get("/employee/{employee_id}/stats")
async def get_employee_stats(
    employee_id: UUID,
    workspace_id: UUID,
    db: Session = Depends(get_db)
):
    """
    Get detailed stats for a specific employee
    """
    employee = db.query(AIEmployee).filter(
        and_(
            AIEmployee.id == employee_id,
            AIEmployee.workspace_id == workspace_id
        )
    ).first()
    
    if not employee:
        return {"error": "Employee not found"}
    
    # Tasks assigned
    total_tasks = db.query(func.count(Task.id)).filter(
        Task.employee_id == employee_id
    ).scalar() or 0
    
    # Tasks completed
    completed_tasks = db.query(func.count(Task.id)).filter(
        and_(
            Task.employee_id == employee_id,
            Task.status == 'completed'
        )
    ).scalar() or 0
    
    # Tasks failed
    failed_tasks = db.query(func.count(Task.id)).filter(
        and_(
            Task.employee_id == employee_id,
            Task.status == 'failed'
        )
    ).scalar() or 0
    
    # Success rate
    success_rate = (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
    
    return {
        "employeeId": str(employee_id),
        "employeeName": employee.name,
        "totalTasks": total_tasks,
        "completedTasks": completed_tasks,
        "failedTasks": failed_tasks,
        "successRate": round(success_rate, 1),
        "isActive": employee.is_active
    }
