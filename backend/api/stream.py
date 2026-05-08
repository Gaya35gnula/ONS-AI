"""
WebSocket endpoints for real-time agent execution streaming.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Dict
import logging

router = APIRouter()

# Active WebSocket connections: {employee_id: websocket}
active_connections: Dict[str, WebSocket] = {}

logger = logging.getLogger(__name__)


@router.websocket("/ws/agent/{employee_id}")
async def agent_execution_stream(websocket: WebSocket, employee_id: str):
    """
    WebSocket endpoint for streaming real-time agent execution events.
    
    Clients connect to this endpoint to receive live updates as the AI
    executes tasks, including thinking, tool execution, and results.
    """
    await websocket.accept()
    active_connections[employee_id] = websocket
    
    logger.info(f"✅ WebSocket connected for employee: {employee_id}")
    
    try:
        # Keep connection alive and listen for any messages (ping/pong)
        while True:
            # Receive text to keep connection alive
            data = await websocket.receive_text()
            logger.debug(f"Received message: {data}")
            
    except WebSocketDisconnect:
        logger.info(f"❌ WebSocket disconnected for employee: {employee_id}")
        active_connections.pop(employee_id, None)
    except Exception as e:
        logger.error(f"❌ WebSocket error for employee {employee_id}: {e}")
        active_connections.pop(employee_id, None)
