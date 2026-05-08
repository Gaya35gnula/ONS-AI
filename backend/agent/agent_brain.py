"""
AgentBrain — the ONE universal brain for every AI employee.

Flow:
  user request
      ↓
  run(employee, query)
      ↓
  1. Load conversation history + entities (memory)
  2. Load knowledge context (RAG)
  3. Detect multi-step? → plan → execute plan
  4. Single step → LLM decides tool + params
  5. Guardrails (confidence, permissions, approval, duplicates)
  6. tool_executor.execute(connector)
  7. Save memory + audit
  8. Return response

No tool-specific logic lives here.
The LLM decides everything. Tools are dumb connectors.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.models.ai_employee import AIEmployee
from backend.services.llm_tool_decision import llm_tool_decision_service
from backend.services.universal_tool_executor import universal_tool_executor
from backend.services.conversation_service import conversation_service
from backend.services.task_planner import task_planner_service
from backend.services.multi_step_executor import multi_step_executor
from backend.services.approval_service import approval_service
from backend.services.audit_service import log_action
from backend.services.tool_registry import get_tools_for_llm

logger = logging.getLogger(__name__)


class AgentBrain:
    """
    ONE universal brain.
    Every AI employee shares this brain.
    The brain uses ANY tool — no separate gmail/jira/slack agents.
    """

    # ── public entry point ──────────────────────────────────────────

    def run(
        self,
        *,
        db: Session,
        employee: AIEmployee,
        query: str,
        user_id: str,
        org_id: str,
        workspace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Universal execution pipeline.

        Returns
        -------
        {
            "answer":      str   – natural-language response to user
            "tool":        str | None – tool that was used
            "tool_result": Any | None – raw tool output
            "reasoning":   str
            "confidence":  float
            "steps":       list[str]  – progress breadcrumbs for frontend
            "multi_step":  bool
            "requires_approval": bool
            "approval_id": str | None
        }
        """
        employee_id = str(employee.id)
        steps: list[str] = []

        # ── 1. MEMORY — conversation history + entities ─────────────
        steps.append("Loading conversation context...")
        history_rows = conversation_service.get_history(
            db=db,
            user_id=user_id,
            employee_id=employee_id,
            limit=10,
            hours=24,
        )
        entities = conversation_service.extract_entities(history_rows)
        formatted_history = conversation_service.format_history_for_llm(history_rows)
        steps.append(f"Context loaded ({len(entities)} entities)")

        # save user message
        conversation_service.save_message(
            db=db,
            user_id=user_id,
            employee_id=employee_id,
            org_id=org_id,
            workspace_id=workspace_id,
            role="user",
            content=query,
        )

        # ── 2. MULTI-STEP detection ────────────────────────────────
        if task_planner_service.is_complex_task(query):
            result = self._run_multi_step(
                db=db,
                employee=employee,
                query=query,
                user_id=user_id,
                org_id=org_id,
                workspace_id=workspace_id,
                entities=entities,
                formatted_history=formatted_history,
                steps=steps,
            )
            if result is not None:
                return result
            # planner decided it's single-step — fall through

        # ── 3. RAG context ──────────────────────────────────────────
        steps.append("Searching knowledge base...")
        context = self._get_rag_context(query, employee, db)

        # ── 4. LLM DECISION — which tool? ──────────────────────────
        steps.append("Deciding best approach...")
        connected_tools = self._get_connected_tools(user_id, db)
        employee_allowed_tools = getattr(employee, "tools", None)

        decision = llm_tool_decision_service.decide_tool(
            query=query,
            connected_tools=connected_tools,
            context=context,
            employee_tools=employee_allowed_tools,
            conversation_history=formatted_history,
            entities=entities,
        )

        # ── 5. GUARDRAILS ──────────────────────────────────────────
        # 5a — entity enrichment
        if decision.get("params"):
            decision["params"] = conversation_service.enrich_params(
                decision["params"], entities
            )

        # 5b — duplicate check
        if decision.get("tool"):
            if conversation_service.was_recent_action(
                history_rows, decision["tool"], lookback=3
            ):
                msg = (
                    f"I just performed '{decision['tool']}' moments ago. "
                    "Are you sure you want me to do this again? If so, please confirm."
                )
                self._save_ai_msg(db, user_id, employee_id, org_id, workspace_id, msg, decision)
                return self._response(
                    answer=msg, steps=steps, decision=decision
                )

        # 5c — validate decision structure + permissions
        status, error_msg = llm_tool_decision_service.validate_decision(
            decision, employee_tools=employee_allowed_tools
        )

        if status == "low_confidence":
            msg = error_msg or "I'm not fully confident. Can you provide more details?"
            self._save_ai_msg(db, user_id, employee_id, org_id, workspace_id, msg, decision)
            return self._response(answer=msg, steps=steps, decision=decision)

        if status == "not_allowed":
            msg = error_msg or "This tool is not enabled for this employee."
            self._save_ai_msg(db, user_id, employee_id, org_id, workspace_id, msg, decision)
            return self._response(answer=msg, steps=steps, decision=decision, error="Tool not allowed")

        if status == "invalid":
            msg = f"Unable to process: {error_msg}"
            self._save_ai_msg(db, user_id, employee_id, org_id, workspace_id, msg, decision)
            return self._response(answer=msg, steps=steps, decision=decision, error=error_msg)

        if status == "no_tool":
            answer = context if context else "I don't have enough information to answer that."
            self._save_ai_msg(db, user_id, employee_id, org_id, workspace_id, answer, decision)
            steps.append("Using knowledge base")
            return self._response(answer=answer, steps=steps, decision=decision)

        # 5d — param validation
        params_ok, missing = llm_tool_decision_service.validate_params(
            decision["tool"], decision["params"]
        )
        if not params_ok:
            msg = f"Missing required field '{missing}'. Please provide it and try again."
            self._save_ai_msg(db, user_id, employee_id, org_id, workspace_id, msg, decision)
            return self._response(answer=msg, steps=steps, decision=decision, error=f"Missing: {missing}")

        # 5e — approval gate
        if approval_service.requires_approval(decision["tool"]):
            risk = approval_service.get_risk_level(decision["tool"])
            steps.append(f"Tool requires approval (risk: {risk})")
            approval = approval_service.create_approval(
                db=db,
                user_id=user_id,
                employee_id=employee_id,
                tool=decision["tool"],
                params=decision["params"],
                org_id=org_id,
                workspace_id=workspace_id,
            )
            msg = f"This action requires approval due to {risk} risk level."
            self._save_ai_msg(db, user_id, employee_id, org_id, workspace_id, msg, decision)
            return self._response(
                answer=msg,
                steps=steps,
                decision=decision,
                requires_approval=True,
                approval_id=str(approval.id),
                risk_level=risk,
            )

        # ── 6. EXECUTE TOOL ────────────────────────────────────────
        connection = self._get_tool_connection(decision["tool"], user_id, db)
        if not connection:
            msg = f"Tool '{decision['tool']}' requires a connection. Please connect it from the Tools page."
            self._save_ai_msg(db, user_id, employee_id, org_id, workspace_id, msg, decision)
            return self._response(answer=msg, steps=steps, decision=decision, error="Tool not connected")

        steps.append(f"Executing {decision['tool']}...")
        try:
            tool_result, tool_summary = universal_tool_executor.execute(
                tool_name=decision["tool"],
                params=decision["params"],
                connection=connection,
                db=db,
                employee=employee,
            )
            steps.append("Completed")
        except Exception as exc:
            steps.append(f"Failed: {exc}")
            self._log_tool(db, org_id, user_id, employee_id, decision, status="failed", error=str(exc))
            msg = f"Tool execution failed: {exc}"
            self._save_ai_msg(db, user_id, employee_id, org_id, workspace_id, msg, decision)
            return self._response(answer=msg, steps=steps, decision=decision, error=str(exc))

        # ── 7. SAVE MEMORY + AUDIT ─────────────────────────────────
        metadata = self._extract_metadata(decision, tool_result)
        conversation_service.save_message(
            db=db,
            user_id=user_id,
            employee_id=employee_id,
            org_id=org_id,
            workspace_id=workspace_id,
            role="tool",
            content=f"Used {decision['tool']}",
            tool_name=decision["tool"],
            metadata=metadata,
        )
        self._log_tool(db, org_id, user_id, employee_id, decision, tool_result=tool_result, tool_summary=tool_summary)

        # ── 8. RESPONSE ────────────────────────────────────────────
        answer = tool_summary
        if context:
            answer = f"{tool_summary}\n\nRelated context: {context[:200]}..."

        conversation_service.save_message(
            db=db,
            user_id=user_id,
            employee_id=employee_id,
            org_id=org_id,
            workspace_id=workspace_id,
            role="ai",
            content=answer,
            confidence=decision.get("confidence", 0.0),
        )

        return self._response(
            answer=answer,
            steps=steps,
            decision=decision,
            tool_result=tool_result,
            sources=self._extract_sources(context),
        )

    # ── multi-step sub-pipeline ─────────────────────────────────────

    def _run_multi_step(
        self,
        *,
        db: Session,
        employee: AIEmployee,
        query: str,
        user_id: str,
        org_id: str,
        workspace_id: Optional[str],
        entities: Dict[str, Any],
        formatted_history: str,
        steps: list[str],
    ) -> Optional[Dict[str, Any]]:
        steps.append("Complex task detected — generating plan...")

        all_tools = get_tools_for_llm()
        connected_tools = self._get_connected_tools(user_id, db)
        employee_allowed_tools = getattr(employee, "tools", None)
        available_tools = self._filter_tools(all_tools, connected_tools, employee_allowed_tools)

        plan = task_planner_service.generate_plan(
            query=query,
            available_tools=available_tools,
            entities=entities,
            conversation_history=formatted_history,
        )

        if not (plan.get("is_multi_step") and plan.get("steps")):
            steps.append("Single action — proceeding normally")
            return None  # fall through to single-step

        steps.append(f"Plan: {len(plan['steps'])} steps")

        connections: Dict[str, Any] = {}
        for tool in connected_tools:
            conn = self._get_tool_connection(tool, user_id, db)
            if conn:
                connections[tool] = conn

        result = multi_step_executor.execute_plan(
            plan=plan,
            employee=employee,
            connections=connections,
            db=db,
            user_id=user_id,
            org_id=org_id,
            workspace_id=workspace_id,
        )

        conversation_service.save_message(
            db=db,
            user_id=user_id,
            employee_id=str(employee.id),
            org_id=org_id,
            workspace_id=workspace_id,
            role="ai",
            content=result["final_result"],
            metadata={"multi_step": True, "num_steps": len(plan["steps"])},
        )

        return {
            "answer": result["final_result"],
            "tool": "multi_step_execution",
            "tool_result": result["results"],
            "reasoning": plan.get("reasoning", "Multi-step execution"),
            "confidence": 1.0,
            "steps": steps + result["steps"],
            "multi_step": True,
            "requires_approval": False,
            "approval_id": None,
            "sources": [],
        }

    # ── helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _response(
        *,
        answer: str,
        steps: list[str],
        decision: Dict[str, Any] | None = None,
        tool_result: Any = None,
        error: str | None = None,
        sources: list | None = None,
        requires_approval: bool = False,
        approval_id: str | None = None,
        risk_level: str | None = None,
    ) -> Dict[str, Any]:
        d = decision or {}
        resp: Dict[str, Any] = {
            "answer": answer,
            "tool": d.get("tool"),
            "tool_result": tool_result,
            "reasoning": d.get("reasoning", ""),
            "confidence": d.get("confidence", 0.0),
            "steps": steps,
            "multi_step": False,
            "requires_approval": requires_approval,
            "approval_id": approval_id,
            "sources": sources or [],
        }
        if error:
            resp["error"] = error
        if risk_level:
            resp["risk_level"] = risk_level
        return resp

    @staticmethod
    def _save_ai_msg(
        db: Session,
        user_id: str,
        employee_id: str,
        org_id: str,
        workspace_id: Optional[str],
        content: str,
        decision: Dict[str, Any],
    ) -> None:
        conversation_service.save_message(
            db=db,
            user_id=user_id,
            employee_id=employee_id,
            org_id=org_id,
            workspace_id=workspace_id,
            role="ai",
            content=content,
            confidence=decision.get("confidence", 0.0),
        )

    @staticmethod
    def _log_tool(
        db: Session,
        org_id: str,
        user_id: str,
        employee_id: str,
        decision: Dict[str, Any],
        *,
        tool_result: Any = None,
        tool_summary: str = "",
        status: str = "success",
        error: str | None = None,
    ) -> None:
        tool_name = decision.get("tool", "")
        parts = tool_name.split(".", 1) if tool_name else ["", ""]
        log_action(
            db=db,
            org_id=org_id,
            user_id=user_id,
            employee_id=employee_id,
            action_type="tool_execution",
            tool_name=parts[0],
            action_name=parts[1] if len(parts) > 1 else parts[0],
            input_data=decision.get("params", {}),
            output_data=tool_result if isinstance(tool_result, dict) else {"summary": tool_summary},
            status=status,
            error=error,
        )

    @staticmethod
    def _extract_metadata(decision: Dict[str, Any], tool_result: Any) -> Dict[str, Any]:
        meta: Dict[str, Any] = {
            "tool": decision.get("tool"),
            "params": decision.get("params"),
        }
        if not isinstance(tool_result, dict):
            return meta

        # universal entity extraction — works for ANY tool
        for key in ("key", "issue_key"):
            if key in tool_result:
                meta["issue_key"] = tool_result[key]
        for key in ("id", "page_id", "document_id"):
            if key in tool_result:
                meta[key] = tool_result[key]
        for key in ("title", "name", "page_title", "document_name"):
            if key in tool_result:
                meta[key] = tool_result[key]
        for key in ("project", "space", "space_key"):
            if key in tool_result:
                meta[key] = tool_result[key]
        for key in ("channel", "channel_id"):
            if key in tool_result:
                meta["channel_id"] = tool_result[key]
        for key in ("ts", "message_ts"):
            if key in tool_result:
                meta["message_ts"] = tool_result[key]
        for key in ("assignee", "user", "email"):
            if key in tool_result:
                meta[key] = tool_result[key]
        return meta

    @staticmethod
    def _get_rag_context(query: str, employee: AIEmployee, db: Session) -> str:
        try:
            import os
            if not os.path.exists(f"storage/knowledge_bases/{employee.id}.pkl"):
                return ""
            from backend.models.employee_knowledge import EmployeeKnowledge

            results = (
                db.query(EmployeeKnowledge)
                .filter(EmployeeKnowledge.org_id == employee.org_id)
                .filter(
                    (EmployeeKnowledge.title.ilike(f"%{query}%"))
                    | (EmployeeKnowledge.raw_content.ilike(f"%{query}%"))
                )
                .limit(3)
                .all()
            )
            if not results:
                return ""
            return "\n\n".join(f"[{r.title}]: {r.raw_content[:200]}..." for r in results)
        except Exception:
            return ""

    @staticmethod
    def _extract_sources(context: str) -> list[dict]:
        if not context:
            return []
        sources = []
        for line in context.split("\n\n"):
            if line.startswith("[") and "]:" in line:
                title = line[1 : line.index("]:")]
                sources.append({"title": title, "type": "knowledge_base"})
        return sources

    @staticmethod
    def _get_connected_tools(user_id: str, db: Session) -> list[str]:
        try:
            rows = db.execute(
                text("SELECT DISTINCT tool FROM connections WHERE user_id = :uid"),
                {"uid": user_id},
            ).fetchall()
            return [r[0] for r in rows]
        except Exception:
            return []

    @staticmethod
    def _get_tool_connection(tool_name: str, user_id: str, db: Session) -> Optional[Dict[str, Any]]:
        try:
            provider = tool_name.split(".")[0]
            row = db.execute(
                text(
                    "SELECT connection_id, provider_config_key, cloud_id "
                    "FROM connections WHERE user_id = :uid AND tool = :prov LIMIT 1"
                ),
                {"uid": user_id, "prov": provider},
            ).fetchone()
            if not row:
                return None
            return {
                "connection_id": row[0],
                "provider_config_key": row[1],
                "cloud_id": row[2],
                "provider": provider,
            }
        except Exception:
            return None

    @staticmethod
    def _filter_tools(
        all_tools: list,
        connected_tools: list[str],
        employee_tools: Optional[list[str]],
    ) -> list[Dict[str, Any]]:
        available = []
        for t in all_tools:
            name = t["name"]
            provider = t.get("provider", "")
            ttype = t["tool_type"]

            if ttype == "rag":
                available.append({"name": name, **t})
                continue
            if ttype == "nango" and provider not in connected_tools:
                continue
            # employee_tools stores provider names like ["jira", "gmail"]
            if employee_tools and provider not in employee_tools:
                continue
            available.append({"name": name, **t})
        return available


# Global singleton — import this everywhere
agent_brain = AgentBrain()
