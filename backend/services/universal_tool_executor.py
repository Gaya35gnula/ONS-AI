"""
🔥 UNIVERSAL TOOL EXECUTOR
Single engine that executes ANY tool (Nango + Custom APIs + RAG)
"""
from __future__ import annotations

import os
from typing import Any, Dict, Optional, Tuple

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.services.tool_registry import TOOL_REGISTRY, get_tool_definition, validate_tool_params
from backend.services.nango_service import nango_service
from backend.models.ai_employee import AIEmployee
from backend.models.employee_knowledge import EmployeeKnowledge


class UniversalToolExecutor:
    """
    🚀 Universal Tool Executor
    
    Executes ANY tool through a single interface:
    - Nango-based tools (Jira, Slack, Gmail, etc.)
    - Custom REST APIs (your company APIs)
    - RAG/Knowledge search
    """
    
    def __init__(self):
        self.nango_secret = os.getenv("NANGO_SECRET_KEY", "")
        self.nango_base_url = os.getenv("NANGO_BASE_URL", "https://api.nango.dev").rstrip("/")
    
    def execute(
        self,
        *,
        tool_name: str,
        params: Dict[str, Any],
        connection: Dict[str, Any],
        db: Session,
        employee: Optional[AIEmployee] = None,
    ) -> Tuple[Dict[str, Any], str]:
        """
        🔥 UNIVERSAL EXECUTION METHOD
        
        Args:
            tool_name: Tool identifier (e.g., "jira.create_issue")
            params: Tool parameters
            connection: Connection details (connection_id, provider, cloud_id, api_key, etc.)
            db: Database session
            employee: AI Employee (for RAG tools)
        
        Returns:
            (result_data, summary_message)
        """
        # 1. Get tool definition from registry
        try:
            tool = get_tool_definition(tool_name)
        except ValueError as e:
            return {"error": str(e)}, f"Tool not found: {tool_name}"
        
        # 2. Validate parameters
        is_valid, error_msg = validate_tool_params(tool_name, params)
        if not is_valid:
            return {"error": error_msg}, f"Invalid parameters: {error_msg}"
        
        # 3. Route to appropriate executor based on tool type
        tool_type = tool["type"]
        
        if tool_type == "nango":
            return self._execute_nango_tool(tool_name, tool, params, connection, db)
        elif tool_type == "custom":
            return self._execute_custom_tool(tool_name, tool, params, connection)
        elif tool_type == "rag":
            return self._execute_rag_tool(tool_name, tool, params, db, employee)
        else:
            return {"error": f"Unknown tool type: {tool_type}"}, f"Unsupported tool type: {tool_type}"
    
    def _execute_nango_tool(
        self,
        tool_name: str,
        tool: Dict[str, Any],
        params: Dict[str, Any],
        connection: Dict[str, Any],
        db: Session,
    ) -> Tuple[Dict[str, Any], str]:
        """
        🟢 NANGO TOOL EXECUTION
        Handles: Jira, Slack, Notion, Gmail, Salesforce, HubSpot, etc.
        """
        provider = tool["provider"]
        endpoint = tool["endpoint"]
        method = tool["method"]
        requires_cloud_id = tool.get("requires_cloud_id", False)
        
        connection_id = connection.get("connection_id")
        if not connection_id:
            return {"error": "Missing connection_id"}, "Connection ID required for Nango tools"
        
        # Handle endpoint templating (e.g., /issue/{issueIdOrKey})
        final_endpoint = self._format_endpoint(endpoint, params)
        
        # Special handling for Jira (needs cloudId)
        cloud_id = connection.get("cloud_id") if requires_cloud_id else None
        
        try:
            # Use nango_service.execute_proxy_request
            if method == "GET":
                result = nango_service.execute_proxy_request(
                    connection_id=connection_id,
                    provider=provider,
                    endpoint=final_endpoint,
                    method="GET",
                    params=params,
                    cloud_id=cloud_id,
                )
            else:
                # POST/PUT/DELETE - send params as JSON body
                result = nango_service.execute_proxy_request(
                    connection_id=connection_id,
                    provider=provider,
                    endpoint=final_endpoint,
                    method=method,
                    json_body=params,
                    cloud_id=cloud_id,
                )
            
            summary = self._generate_summary(tool_name, method, params, result)
            return result, summary
            
        except Exception as e:
            error_msg = str(e)
            return {"error": error_msg}, f"Nango tool execution failed: {error_msg}"
    
    def _execute_custom_tool(
        self,
        tool_name: str,
        tool: Dict[str, Any],
        params: Dict[str, Any],
        connection: Dict[str, Any],
    ) -> Tuple[Dict[str, Any], str]:
        """
        🔵 CUSTOM API EXECUTION
        Handles: Your company's internal APIs
        """
        url = tool["url"]
        method = tool["method"]
        
        # Format URL with path parameters if needed
        final_url = self._format_endpoint(url, params)
        
        # Build headers with auth
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        
        # Add authentication
        api_key = connection.get("api_key")
        auth_type = connection.get("auth_type", "bearer")
        
        if api_key:
            if auth_type == "bearer":
                headers["Authorization"] = f"Bearer {api_key}"
            elif auth_type == "api-key":
                headers["X-API-Key"] = api_key
            elif auth_type == "basic":
                # For basic auth, connection should have username/password
                import base64
                username = connection.get("username", "")
                password = connection.get("password", "")
                credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
                headers["Authorization"] = f"Basic {credentials}"
        
        try:
            timeout = httpx.Timeout(30.0, connect=5.0)
            with httpx.Client(timeout=timeout) as client:
                if method == "GET":
                    response = client.get(final_url, headers=headers, params=params)
                elif method == "POST":
                    response = client.post(final_url, headers=headers, json=params)
                elif method == "PUT":
                    response = client.put(final_url, headers=headers, json=params)
                elif method == "DELETE":
                    response = client.delete(final_url, headers=headers)
                else:
                    return {"error": f"Unsupported method: {method}"}, f"Unsupported HTTP method: {method}"
                
                response.raise_for_status()
                result = response.json() if response.content else {"status": "success"}
                
                summary = self._generate_summary(tool_name, method, params, result)
                return result, summary
                
        except Exception as e:
            error_msg = str(e)
            return {"error": error_msg}, f"Custom API execution failed: {error_msg}"
    
    def _execute_rag_tool(
        self,
        tool_name: str,
        tool: Dict[str, Any],
        params: Dict[str, Any],
        db: Session,
        employee: Optional[AIEmployee],
    ) -> Tuple[Dict[str, Any], str]:
        """
        🟣 RAG / KNOWLEDGE SEARCH
        Handles: Internal knowledge base queries
        """
        if not employee:
            return {"error": "Employee required for RAG tools"}, "RAG tools require employee context"
        
        if tool_name == "knowledge.search":
            return self._execute_knowledge_search(params, db, employee)
        elif tool_name == "knowledge.summary":
            return self._execute_knowledge_summary(db, employee)
        else:
            return {"error": f"Unknown RAG tool: {tool_name}"}, f"RAG tool not implemented: {tool_name}"
    
    def _execute_knowledge_search(
        self,
        params: Dict[str, Any],
        db: Session,
        employee: AIEmployee,
    ) -> Tuple[Dict[str, Any], str]:
        """Search employee knowledge base."""
        query = params.get("query", "").strip()
        limit = min(int(params.get("limit", 5)), 10)
        
        if not query:
            return {"error": "Query required"}, "Knowledge search requires a query"
        
        # Search in employee_knowledge table
        results = (
            db.query(EmployeeKnowledge)
            .filter(EmployeeKnowledge.org_id == employee.org_id)
            .filter(
                (EmployeeKnowledge.title.ilike(f"%{query}%"))
                | (EmployeeKnowledge.raw_content.ilike(f"%{query}%"))
            )
            .order_by(EmployeeKnowledge.created_at.desc())
            .limit(limit)
            .all()
        )
        
        matches = [
            {
                "knowledge_id": str(item.id),
                "title": item.title,
                "type": item.type,
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
            for item in results
        ]
        
        summary = f"Found {len(matches)} knowledge entr{'y' if len(matches) == 1 else 'ies'} matching '{query}'"
        
        return {"query": query, "matches": matches, "count": len(matches)}, summary
    
    def _execute_knowledge_summary(
        self,
        db: Session,
        employee: AIEmployee,
    ) -> Tuple[Dict[str, Any], str]:
        """Get knowledge base summary."""
        count = (
            db.query(EmployeeKnowledge)
            .filter(EmployeeKnowledge.org_id == employee.org_id)
            .count()
        )
        
        return {"total_entries": count}, f"Knowledge base contains {count} entries"
    
    def _format_endpoint(self, endpoint: str, params: Dict[str, Any]) -> str:
        """Replace {param} placeholders in endpoint with actual values."""
        formatted = endpoint
        for key, value in params.items():
            placeholder = f"{{{key}}}"
            if placeholder in formatted:
                formatted = formatted.replace(placeholder, str(value))
        return formatted
    
    def _generate_summary(
        self,
        tool_name: str,
        method: str,
        params: Dict[str, Any],
        result: Dict[str, Any],
    ) -> str:
        """Generate human-readable summary of tool execution."""
        # Extract key info based on tool type
        if "jira" in tool_name:
            if "create" in tool_name:
                issue_key = result.get("key", "")
                return f"Created Jira issue: {issue_key}"
            elif "get" in tool_name or "search" in tool_name:
                issues = result.get("issues", [])
                count = len(issues) if isinstance(issues, list) else result.get("total", 0)
                return f"Retrieved {count} Jira issue(s)"
            elif "update" in tool_name:
                return "Updated Jira issue successfully"
        
        elif "slack" in tool_name:
            if "send" in tool_name:
                return f"Sent Slack message to channel: {params.get('channel', 'unknown')}"
            elif "list" in tool_name:
                channels = result.get("channels", [])
                return f"Retrieved {len(channels)} Slack channel(s)"
        
        elif "notion" in tool_name:
            if "create" in tool_name:
                return "Created Notion page successfully"
            elif "search" in tool_name:
                results = result.get("results", [])
                return f"Found {len(results)} Notion page(s)"
        
        # Default summary
        return f"Executed {tool_name} successfully"


# 🚀 Global instance
universal_tool_executor = UniversalToolExecutor()
