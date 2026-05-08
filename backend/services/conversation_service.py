"""
💬 CONVERSATION SERVICE
Manages conversation history storage and retrieval

This is what makes AI employees feel like real employees -
they remember what you talked about.
"""
from typing import Any, Dict, List, Optional
from uuid import UUID
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from backend.models.conversation import Conversation


def _to_uuid(val) -> UUID:
    """Coerce a string or UUID into a UUID object."""
    if isinstance(val, UUID):
        return val
    return UUID(str(val))


BLOCKED_USER_IDS = frozenset({
    "00000000-0000-0000-0000-000000000000",
})


class ConversationService:
    """Service for managing conversation history."""
    
    @staticmethod
    def save_message(
        db: Session,
        user_id: str,
        employee_id: str,
        org_id: str,
        workspace_id: Optional[str],
        role: str,
        content: str,
        tool_name: Optional[str] = None,
        confidence: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Conversation:
        """
        Save a message to conversation history.
        
        Args:
            db: Database session
            user_id: User who sent/received the message
            employee_id: AI employee involved
            org_id: Organization ID
            workspace_id: Workspace ID (optional)
            role: "user", "ai", "tool", or "system"
            content: Message content
            tool_name: If role="tool", which tool was used
            confidence: If role="ai", confidence score
            metadata: Structured entity data
            
        Returns:
            Conversation: Created conversation record
        """
        if not user_id:
            raise ValueError("user_id is required for save_message")
        if str(user_id) in BLOCKED_USER_IDS:
            raise ValueError(f"Invalid user_id: placeholder {user_id} is not allowed")

        confidence_str = f"{confidence:.2f}" if confidence is not None else None
        
        message = Conversation(
            user_id=user_id,
            employee_id=employee_id,
            org_id=org_id,
            workspace_id=workspace_id,
            role=role,
            content=content,
            tool_name=tool_name,
            confidence=confidence_str,
            metadata_store=metadata or {},
        )
        
        try:
            db.add(message)
            db.commit()
            db.refresh(message)
        except Exception:
            db.rollback()
            raise
        
        return message
    
    @staticmethod
    def get_history(
        db: Session,
        user_id: str,
        employee_id: str,
        limit: int = 10,
        hours: int = 24,
    ) -> List[Dict[str, Any]]:
        """
        Fetch conversation history for context.
        
        Args:
            db: Database session
            user_id: User ID
            employee_id: Employee ID
            limit: Maximum number of messages (default: 10)
            hours: Hours to look back (default: 24)
            
        Returns:
            List of conversation messages in chronological order
            Format: [{"role": "user", "content": "...", "tool_name": "..."}, ...]
        """
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        
        messages = (
            db.query(Conversation)
            .filter(
                Conversation.user_id == _to_uuid(user_id),
                Conversation.employee_id == _to_uuid(employee_id),
                Conversation.created_at >= cutoff,
            )
            .order_by(Conversation.created_at.desc())
            .limit(limit)
            .all()
        )
        
        # Return in chronological order (oldest first)
        return [
            {
                "role": msg.role,
                "content": msg.content,
                "tool_name": msg.tool_name,
                "confidence": msg.confidence,
                "metadata": msg.metadata_store or {},  # 🧠 Include entity data
                "created_at": msg.created_at.isoformat(),
            }
            for msg in reversed(messages)
        ]
    
    @staticmethod
    def get_full_conversation(
        db: Session,
        user_id: str,
        employee_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        Get full conversation history for display in UI.
        
        Similar to get_history but returns more messages and includes all metadata.
        """
        messages = (
            db.query(Conversation)
            .filter(
                Conversation.user_id == user_id,
                Conversation.employee_id == employee_id,
            )
            .order_by(Conversation.created_at.asc())
            .limit(limit)
            .all()
        )
        
        return [
            {
                "id": str(msg.id),
                "role": msg.role,
                "content": msg.content,
                "tool_name": msg.tool_name,
                "confidence": float(msg.confidence) if msg.confidence else None,
                "metadata": msg.metadata_store or {},  # 🧠 Include entity data
                "created_at": msg.created_at.isoformat(),
            }
            for msg in messages
        ]
    
    @staticmethod
    def clear_history(
        db: Session,
        user_id: str,
        employee_id: str,
    ) -> int:
        """
        Clear conversation history.
        
        Returns:
            Number of messages deleted
        """
        count = (
            db.query(Conversation)
            .filter(
                Conversation.user_id == user_id,
                Conversation.employee_id == employee_id,
            )
            .delete()
        )
        
        db.commit()
        return count
    
    @staticmethod
    def format_history_for_llm(history: List[Dict[str, Any]]) -> str:
        """
        Format conversation history for LLM prompt.
        
        Args:
            history: List of conversation messages
            
        Returns:
            Formatted string for LLM context
        """
        if not history:
            return "No previous conversation."
        
        formatted = []
        for msg in history:
            role = msg["role"]
            content = msg["content"]
            
            if role == "user":
                formatted.append(f"User: {content}")
            elif role == "ai":
                formatted.append(f"Assistant: {content}")
            elif role == "tool":
                tool_name = msg.get("tool_name", "unknown")
                formatted.append(f"[Tool Used: {tool_name}]")
        
        return "\n".join(formatted)
    
    @staticmethod
    def extract_entities(history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        🧠 Extract known entities from conversation history.
        
        This enables AI to understand references like:
        - "it" → last_issue
        - "that user" → last_user
        - "the page" → last_page
        
        Args:
            history: List of conversation messages with metadata
            
        Returns:
            Dict of known entities (e.g., {"last_issue": "PROJ-123", "last_user": "john@example.com"})
        """
        entities = {}
        
        # Walk through history, newest entities override older ones
        for msg in history:
            meta = msg.get("metadata", {})
            if not meta:
                continue
            
            # Extract Jira entities
            if meta.get("issue_key"):
                entities["last_issue"] = meta["issue_key"]
                entities["last_issue_project"] = meta.get("project", "")
            
            # Extract user entities
            if meta.get("user"):
                entities["last_user"] = meta["user"]
            if meta.get("assignee"):
                entities["last_assignee"] = meta["assignee"]
            
            # Extract Confluence entities
            if meta.get("page_id"):
                entities["last_page"] = meta["page_id"]
                entities["last_page_title"] = meta.get("page_title", "")
            if meta.get("space_key"):
                entities["last_space"] = meta["space_key"]
            
            # Extract Slack entities
            if meta.get("channel_id"):
                entities["last_channel"] = meta["channel_id"]
            if meta.get("message_ts"):
                entities["last_message"] = meta["message_ts"]
            
            # Extract document entities
            if meta.get("document_id"):
                entities["last_document"] = meta["document_id"]
            
            # Extract generic tool info
            if meta.get("tool"):
                entities["last_tool"] = meta["tool"]
        
        return entities
    
    @staticmethod
    def was_recent_action(history: List[Dict[str, Any]], tool_name: str, lookback: int = 5) -> bool:
        """
        🛡️ Check if a tool was recently used to prevent duplicate actions.
        
        Args:
            history: List of conversation messages
            tool_name: Tool to check (e.g., "jira.create_issue")
            lookback: Number of recent messages to check (default: 5)
            
        Returns:
            True if tool was used in last N messages
        """
        recent = history[-lookback:] if len(history) > lookback else history
        
        for msg in recent:
            meta = msg.get("metadata", {})
            if meta.get("tool") == tool_name:
                return True
        
        return False
    
    @staticmethod
    def enrich_params(params: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
        """
        🚀 Auto-inject missing parameters from known entities.
        
        If user says "Assign it to John" without specifying issue_key,
        we automatically inject last_issue.
        
        Args:
            params: Tool parameters from LLM decision
            entities: Known entities from conversation
            
        Returns:
            Enriched parameters with auto-injected values
        """
        enriched = params.copy()
        
        # Jira enrichment
        if "issue_key" not in enriched and "last_issue" in entities:
            enriched["issue_key"] = entities["last_issue"]
        
        if "project" not in enriched and "last_issue_project" in entities:
            enriched["project"] = entities["last_issue_project"]
        
        # Confluence enrichment
        if "page_id" not in enriched and "last_page" in entities:
            enriched["page_id"] = entities["last_page"]
        
        if "space_key" not in enriched and "last_space" in entities:
            enriched["space_key"] = entities["last_space"]
        
        # Slack enrichment
        if "channel" not in enriched and "last_channel" in entities:
            enriched["channel"] = entities["last_channel"]
        
        return enriched


# Global service instance
conversation_service = ConversationService()
