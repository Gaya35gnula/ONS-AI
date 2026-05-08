from __future__ import annotations

from typing import Any, Dict, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.models.ai_employee import AIEmployee
from backend.models.employee_knowledge import EmployeeKnowledge
from backend.models.tool import ToolDefinition


class ToolExecutionError(Exception):
    """Raised when a tool cannot be executed due to invalid configuration or input."""


class ToolExecutionService:
    def __init__(self) -> None:
        self._handlers = {
            "knowledge.search": self._execute_knowledge_search,
            "knowledge.summary": self._execute_knowledge_summary,
        }

    def execute(
        self,
        *,
        tool: ToolDefinition,
        operation: str,
        parameters: Dict[str, Any],
        db: Session,
        employee: AIEmployee,
    ) -> Tuple[Dict[str, Any], str]:
        operation_key = operation.strip()
        if not operation_key:
            raise ToolExecutionError("Operation is required for execution")

        handler_key = tool.executor_key or operation_key
        handler = self._handlers.get(handler_key)
        if handler is None:
            raise ToolExecutionError(
                f"Tool '{tool.name}' is not configured for execution (missing handler '{handler_key}')."
            )

        return handler(tool=tool, operation=operation_key, parameters=parameters, db=db, employee=employee)

    def _execute_knowledge_search(
        self,
        *,
        tool: ToolDefinition,
        operation: str,
        parameters: Dict[str, Any],
        db: Session,
        employee: AIEmployee,
    ) -> Tuple[Dict[str, Any], str]:
        query = (parameters.get("query") or "").strip()
        limit = parameters.get("limit", 5)
        try:
            limit_value = max(1, min(int(limit), 10))
        except (TypeError, ValueError):
            limit_value = 5

        if not query:
            raise ToolExecutionError("Query parameter is required for knowledge search")

        raw_results = (
            db.query(EmployeeKnowledge)
            .filter(EmployeeKnowledge.org_id == employee.org_id)
            .filter(
                (EmployeeKnowledge.title.ilike(f"%{query}%"))
                | (EmployeeKnowledge.raw_content.ilike(f"%{query}%"))
            )
            .order_by(EmployeeKnowledge.created_at.desc())
            .limit(limit_value)
            .all()
        )

        matches = [
            {
                "knowledge_id": str(item.id),
                "title": item.title,
                "knowledge_type": item.type,
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
            for item in raw_results
        ]

        if not matches:
            summary = "No knowledge entries matched the requested query."
        else:
            summary = (
                f"Found {len(matches)} knowledge entr{'y' if len(matches) == 1 else 'ies'} matching the query "
                f"'{query}'."
            )

        payload = {
            "query": query,
            "matches": matches,
            "limit": limit_value,
        }
        return payload, summary

    def _execute_knowledge_summary(
        self,
        *,
        tool: ToolDefinition,
        operation: str,
        parameters: Dict[str, Any],
        db: Session,
        employee: AIEmployee,
    ) -> Tuple[Dict[str, Any], str]:
        counts = (
            db.query(EmployeeKnowledge.type, func.count(EmployeeKnowledge.id))
            .filter(EmployeeKnowledge.org_id == employee.org_id)
            .group_by(EmployeeKnowledge.type)
            .all()
        )

        breakdown = [
            {
                "knowledge_type": knowledge_type,
                "count": int(count),
            }
            for knowledge_type, count in counts
        ]

        total_entries = sum(item["count"] for item in breakdown)
        if total_entries:
            summary = (
                f"Compiled a read-only summary of {total_entries} knowledge entries across {len(breakdown)} categories."
            )
        else:
            summary = "No knowledge entries are available for this organization yet."

        payload = {
            "total_entries": total_entries,
            "breakdown": breakdown,
        }
        return payload, summary
