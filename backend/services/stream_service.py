"""
Service for streaming real-time execution events to connected WebSocket clients.
"""

from backend.api.stream import active_connections
import json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


async def send_step(employee_id: str, step: Dict[str, Any]) -> bool:
    """
    Send a real-time execution step to the connected WebSocket client.
    
    Args:
        employee_id: The employee ID to send the step to
        step: Step data containing:
            - type: "node" (graph node)
            - label: Display label (e.g., "Thinking...", "Creating Jira issue...")
            - status: "running" | "done" | "failed"
            - data: Optional additional data (input, output, error)
            
    Returns:
        True if sent successfully, False otherwise
    """
    ws = active_connections.get(employee_id)
    
    if not ws:
        logger.debug(f"No WebSocket connection for employee {employee_id}")
        return False
    
    try:
        await ws.send_text(json.dumps(step))
        logger.info(f"📤 Sent step to {employee_id}: {step.get('label', 'Unknown')}")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to send step to {employee_id}: {e}")
        active_connections.pop(employee_id, None)
        return False


async def send_node(
    employee_id: str,
    label: str,
    status: str = "running",
    node_type: str = "default",
    data: Optional[Dict[str, Any]] = None
) -> bool:
    """
    Convenience method to send a node event.
    
    Args:
        employee_id: Employee ID
        label: Node label (e.g., "Thinking...", "Creating Jira issue")
        status: "running" | "done" | "failed"
        node_type: Node type icon (e.g., "thinking", "tool", "rag", "chat")
        data: Optional additional data
    """
    step = {
        "type": "node",
        "label": label,
        "status": status,
        "node_type": node_type,
        "data": data or {}
    }
    return await send_step(employee_id, step)


async def send_edge(
    employee_id: str,
    source: str,
    target: str,
    animated: bool = True
) -> bool:
    """
    Send an edge event to connect two nodes.
    
    Args:
        employee_id: Employee ID
        source: Source node ID
        target: Target node ID
        animated: Whether edge should be animated
    """
    step = {
        "type": "edge",
        "source": source,
        "target": target,
        "animated": animated
    }
    return await send_step(employee_id, step)


async def send_update(
    employee_id: str,
    node_id: str,
    status: str,
    data: Optional[Dict[str, Any]] = None
) -> bool:
    """
    Update an existing node's status and data.
    
    Args:
        employee_id: Employee ID
        node_id: Node ID to update
        status: New status ("running" | "done" | "failed")
        data: Additional data to merge
    """
    step = {
        "type": "update",
        "node_id": node_id,
        "status": status,
        "data": data or {}
    }
    return await send_step(employee_id, step)
