"""
AGENT EXECUTION API
Thin API layer that delegates ALL logic to AgentBrain.

Flow:
  HTTP request → validate → agent_brain.run() → response
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.dependencies import get_db
from backend.models.ai_employee import AIEmployee
from backend.agent.agent_brain import agent_brain
from backend.services.llm_tool_decision import llm_tool_decision_service
from backend.services.conversation_service import conversation_service
from backend.services.stream_service import send_node


router = APIRouter(prefix="/api/agent", tags=["agent"])


@router.post("/execute")
async def execute_agent_query(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    MAIN AGENT EXECUTION ENDPOINT

    Validates input, streams progress nodes, delegates to AgentBrain.
    """
    query = payload.get("query", "").strip()
    employee_id = payload.get("employee_id")

    if not query:
        raise HTTPException(status_code=400, detail="Query is required")
    if not employee_id:
        raise HTTPException(status_code=400, detail="employee_id is required")

    user_id = auth["user_id"]
    org_id = auth["org_id"]
    workspace_id = auth.get("workspace_id")

    # Load employee
    employee = (
        db.query(AIEmployee)
        .filter(AIEmployee.id == employee_id)
        .filter(AIEmployee.org_id == org_id)
        .first()
    )
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    # Stream: query received
    await send_node(
        employee_id=employee_id,
        label="User Query",
        status="done",
        node_type="chat",
        data={"query": query},
    )

    # Stream: thinking
    await send_node(
        employee_id=employee_id,
        label="Processing...",
        status="running",
        node_type="thinking",
    )

    # === ONE BRAIN — all logic lives here ===
    result = agent_brain.run(
        db=db,
        employee=employee,
        query=query,
        user_id=user_id,
        org_id=org_id,
        workspace_id=workspace_id,
    )

    # Stream: done
    tool = result.get("tool")
    status_label = f"{tool} completed" if tool else "Response ready"
    node_status = "done" if not result.get("error") else "failed"
    await send_node(
        employee_id=employee_id,
        label=status_label,
        status=node_status,
        node_type="tool" if tool else "thinking",
        data={"tool": tool, "confidence": result.get("confidence")},
    )

    # Map brain output to API contract
    return {
        "steps": result.get("steps", []),
        "tool": result.get("tool"),
        "result": result.get("answer", ""),
        "reasoning": result.get("reasoning", ""),
        "confidence": result.get("confidence", 0.0),
        "tool_result": result.get("tool_result"),
        "sources": result.get("sources", []),
        "multi_step": result.get("multi_step", False),
        "requires_approval": result.get("requires_approval", False),
        "approval_id": result.get("approval_id"),
        "risk_level": result.get("risk_level"),
        "error": result.get("error"),
    }



# ── helpers for utility endpoints ────────────────────────────────


def _get_connected_tools(user_id: str, db: Session) -> list[str]:
    try:
        rows = db.execute(
            text("SELECT DISTINCT tool FROM connections WHERE user_id = :user_id"),
            {"user_id": user_id},
        ).fetchall()
        return [row[0] for row in rows]
    except Exception:
        return []


@router.get("/tools/available")
def get_available_tools(
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get list of tools available to the user based on connected integrations.
    """
    user_id = auth["user_id"]
    
    # Get connected tools
    connected = _get_connected_tools(user_id, db)
    
    # Get all tools from registry
    from backend.services.tool_registry import TOOL_REGISTRY
    
    available_tools = {}
    for tool_name, tool_def in TOOL_REGISTRY.items():
        provider = tool_def.get("provider", "")
        tool_type = tool_def["type"]
        
        # RAG tools always available
        if tool_type == "rag":
            available_tools[tool_name] = {
                "description": tool_def.get("description", ""),
                "type": tool_type,
                "connected": True,
            }
        # Nango tools require connection
        elif tool_type == "nango" and provider in connected:
            available_tools[tool_name] = {
                "description": tool_def.get("description", ""),
                "type": tool_type,
                "provider": provider,
                "connected": True,
            }
    
    return {
        "available_tools": available_tools,
        "connected_providers": connected,
        "total_tools": len(available_tools),
    }


@router.post("/debug/decision")
def debug_tool_decision(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Debug endpoint to test tool decision without execution.
    """
    query = payload.get("query", "")
    user_id = auth["user_id"]
    
    if not query:
        raise HTTPException(status_code=400, detail="Query is required")
    
    connected_tools = _get_connected_tools(user_id, db)
    
    decision = llm_tool_decision_service.decide_tool(
        query=query,
        connected_tools=connected_tools,
        context=None,
        employee_tools=None,
    )
    
    return {
        "query": query,
        "decision": decision,
        "connected_tools": connected_tools,
    }


@router.get("/conversations")
def get_conversations(
    employee_id: str,
    limit: int = 50,
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    🗨️ Get conversation history for an AI employee.
    
    Query Parameters:
        employee_id: AI employee ID
        limit: Max number of messages to fetch (default: 50)
    
    Returns:
        List of conversation messages with metadata
    """
    user_id = auth["user_id"]
    org_id = auth["org_id"]
    
    # Verify employee belongs to user's org
    employee = (
        db.query(AIEmployee)
        .filter(AIEmployee.id == employee_id)
        .filter(AIEmployee.org_id == org_id)
        .first()
    )
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    # Get full conversation history
    history = conversation_service.get_full_conversation(
        db=db,
        user_id=user_id,
        employee_id=employee_id,
        limit=limit,
    )
    
    return {
        "conversations": history,
        "count": len(history),
        "employee_id": employee_id,
    }
