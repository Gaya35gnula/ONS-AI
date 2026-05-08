"""
🔒 APPROVAL API ENDPOINTS
API for approving/rejecting actions and executing approved actions
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.dependencies import get_db
from backend.services.approval_service import approval_service
from backend.services.conversation_service import conversation_service


router = APIRouter(prefix="/api/approvals", tags=["approvals"])


@router.post("/{approval_id}/approve")
def approve_action(
    approval_id: str,
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Approve an action
    
    POST /api/approvals/{approval_id}/approve
    
    Returns:
    {
        "status": "approved",
        "approval": {...}
    }
    """
    user_id = auth.get("user_id") or auth.get("sub")
    
    try:
        approval = approval_service.approve_action(
            db=db,
            approval_id=approval_id,
            approved_by=user_id,
        )
        
        # Save to conversation memory
        conversation_service.save_message(
            db=db,
            user_id=approval.user_id,
            employee_id=str(approval.employee_id),
            org_id=approval.org_id,
            workspace_id=approval.workspace_id,
            role="system",
            content=f"✅ Action approved: {approval.tool}",
            metadata={
                "approval_id": approval.id,
                "approved": True,
            },
        )
        
        return {
            "status": "approved",
            "approval": approval.to_dict(),
        }
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to approve action: {str(e)}")


@router.post("/{approval_id}/reject")
def reject_action(
    approval_id: str,
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Reject an action
    
    POST /api/approvals/{approval_id}/reject
    Body: { "reason": "optional rejection reason" }
    
    Returns:
    {
        "status": "rejected",
        "approval": {...}
    }
    """
    user_id = auth.get("user_id") or auth.get("sub")
    reason = payload.get("reason")
    
    try:
        approval = approval_service.reject_action(
            db=db,
            approval_id=approval_id,
            rejected_by=user_id,
            reason=reason,
        )
        
        # Save to conversation memory
        conversation_service.save_message(
            db=db,
            user_id=approval.user_id,
            employee_id=str(approval.employee_id),
            org_id=approval.org_id,
            workspace_id=approval.workspace_id,
            role="system",
            content=f"❌ Action rejected: {approval.tool}",
            metadata={
                "approval_id": approval.id,
                "rejected": True,
                "reason": reason,
            },
        )
        
        return {
            "status": "rejected",
            "approval": approval.to_dict(),
        }
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reject action: {str(e)}")


@router.post("/{approval_id}/execute")
def execute_approved_action(
    approval_id: str,
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Execute an approved action
    
    POST /api/approvals/{approval_id}/execute
    
    This endpoint is called after approval to execute the action.
    
    Returns:
    {
        "success": true,
        "result": {...},
        "summary": "..."
    }
    """
    user_id = auth.get("user_id") or auth.get("sub")
    
    try:
        # Get approval
        approval = approval_service.get_approval(db, approval_id)
        if not approval:
            raise HTTPException(status_code=404, detail="Approval not found")
        
        # Check if user owns this approval
        if approval.user_id != user_id:
            raise HTTPException(status_code=403, detail="Not authorized to execute this approval")
        
        # Get connection (import here to avoid circular import)
        from backend.api.agent_execution import _get_tool_connection
        
        connection = _get_tool_connection(approval.tool, user_id, db)
        if not connection:
            raise HTTPException(status_code=400, detail=f"Tool {approval.tool} not connected")
        
        # Execute
        result = approval_service.execute_approved_action(
            db=db,
            approval_id=approval_id,
            connection=connection,
        )
        
        # Save to conversation memory
        if result["success"]:
            conversation_service.save_message(
                db=db,
                user_id=approval.user_id,
                employee_id=str(approval.employee_id),
                org_id=approval.org_id,
                workspace_id=approval.workspace_id,
                role="tool",
                content=f"✅ Executed: {approval.tool}",
                metadata={
                    "approval_id": approval.id,
                    "tool": approval.tool,
                    "executed": True,
                },
            )
        else:
            conversation_service.save_message(
                db=db,
                user_id=approval.user_id,
                employee_id=str(approval.employee_id),
                org_id=approval.org_id,
                workspace_id=approval.workspace_id,
                role="system",
                content=f"❌ Execution failed: {approval.tool}",
                metadata={
                    "approval_id": approval.id,
                    "error": result.get("error"),
                },
            )
        
        return result
    
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to execute action: {str(e)}")


@router.get("/pending")
def get_pending_approvals(
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get all pending approvals for current user
    
    GET /api/approvals/pending
    
    Returns:
    {
        "count": 3,
        "approvals": [...]
    }
    """
    user_id = auth.get("user_id") or auth.get("sub")
    
    try:
        approvals = approval_service.get_pending_approvals(
            db=db,
            user_id=user_id,
        )
        
        return {
            "count": len(approvals),
            "approvals": [a.to_dict() for a in approvals],
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get pending approvals: {str(e)}")


@router.get("/{approval_id}")
def get_approval(
    approval_id: str,
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get approval details
    
    GET /api/approvals/{approval_id}
    
    Returns:
    {
        "approval": {...}
    }
    """
    user_id = auth.get("user_id") or auth.get("sub")
    
    try:
        approval = approval_service.get_approval(db, approval_id)
        if not approval:
            raise HTTPException(status_code=404, detail="Approval not found")
        
        # Check if user owns this approval
        if approval.user_id != user_id:
            raise HTTPException(status_code=403, detail="Not authorized to view this approval")
        
        return {
            "approval": approval.to_dict(),
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get approval: {str(e)}")
