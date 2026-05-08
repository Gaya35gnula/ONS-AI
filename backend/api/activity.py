"""
Activity API - Real-time activity tracking and streaming
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_, desc
from datetime import datetime
from uuid import UUID
from typing import Optional, List
from pydantic import BaseModel

from backend.auth import get_current_user
from backend.dependencies import get_db

router = APIRouter(prefix="/activity", tags=["activity"])


class ActivityCreate(BaseModel):
    activity_type: str
    actor: str
    action: str
    target: Optional[str] = None
    details: Optional[str] = None
    status: str = "success"


class ActivityResponse(BaseModel):
    id: str
    timestamp: datetime
    activity_type: str
    actor: str
    action: str
    target: Optional[str]
    details: Optional[str]
    status: str
    
    class Config:
        from_attributes = True


@router.get("/recent")
async def get_recent_activities(
    limit: int = Query(default=50, le=200),
    auth: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get recent activity feed for the workspace
    Returns dummy data for now - will integrate with execution logs
    """
    # TODO: Query from execution_logs or activity_logs table
    # For now, return sample activities
    
    activities = [
        {
            "id": "1",
            "timestamp": datetime.utcnow().isoformat(),
            "activity_type": "task",
            "actor": "Support Agent",
            "action": "Task created",
            "target": "Handle customer inquiry",
            "details": "Task assigned and ready for execution",
            "status": "success"
        }
    ]
    
    return {
        "activities": activities,
        "count": len(activities),
    }


@router.post("/log")
async def log_activity(
    workspace_id: UUID,
    activity: ActivityCreate,
    db: Session = Depends(get_db)
):
    """
    Log a new activity event
    This will be called by the execution engine to track activities
    """
    # TODO: Insert into activity_logs table
    # For now, just return success
    
    return {
        "success": True,
        "activity": {
            "id": "new-activity-id",
            "timestamp": datetime.utcnow().isoformat(),
            **activity.dict()
        }
    }


@router.get("/stream/{employee_id}")
async def get_employee_activity_stream(
    employee_id: UUID,
    workspace_id: UUID,
    limit: int = Query(default=20, le=100),
    db: Session = Depends(get_db)
):
    """
    Get activity stream for a specific employee
    """
    # TODO: Query from execution_logs filtered by employee_id
    
    return {
        "employeeId": str(employee_id),
        "activities": [],
        "count": 0
    }
