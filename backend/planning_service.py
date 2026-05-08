from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple
from uuid import uuid4

from sqlalchemy.orm import Session

from backend.models.ai_employee import AIEmployee
from backend.models.autonomy_policy import AutonomyPolicy
from backend.models.employee_knowledge import EmployeeKnowledge
from backend.models.plan import Plan
from backend.models.task import Task
from backend.models.tool import EmployeeToolAssignment, EmployeeToolSkill, ToolDefinition, ToolOperation
from backend.reasoning_service import ReasoningService

STEP_TYPES = {"THINK", "TOOL", "DRAFT", "APPROVAL", "ROUTE"}
RISK_LEVEL_SCORES = {"low": 0.35, "medium": 0.6, "high": 0.85}
LOW_RISK_THRESHOLD = 0.45
HIGH_CONF_THRESHOLD = 0.7
MAX_TOOL_STEPS = 3


@dataclass
class SkillContext:
    tool: ToolDefinition
    operation: ToolOperation
    skill: EmployeeToolSkill


@dataclass
class PlanValidationResult:
    status: str
    issues: List[str]
    auto_approved: bool
    policy_mode: str
    notes: List[str]
    evaluated_at: datetime

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "issues": self.issues,
            "auto_approved": self.auto_approved,
            "policy_mode": self.policy_mode,
            "notes": self.notes,
            "evaluated_at": self.evaluated_at.isoformat(),
        }


class PlanningService:
    def __init__(self, reasoning_service: Optional[ReasoningService] = None) -> None:
        self._reasoning = reasoning_service or ReasoningService()

    def generate_plan(self, *, db: Session, task: Task, employee: AIEmployee) -> Plan:
        plan = (
            db.query(Plan)
            .filter(Plan.task_id == task.id)
            .one_or_none()
        )

        knowledge_chunks, skill_context = self._collect_context(db=db, employee=employee)
        steps = self._build_steps(task=task, employee=employee, knowledge_chunks=knowledge_chunks, skill_context=skill_context)
        risk_score = self._calculate_risk_score(steps)
        confidence_score = self._calculate_confidence_score(knowledge_chunks, skill_context)

        plan_payload = {
            "task": {
                "id": str(task.id),
                "title": task.title,
                "description": task.description,
            },
            "employee": {
                "id": str(employee.id),
                "role": employee.role,
            },
            "generated_at": datetime.utcnow().isoformat(),
            "steps": steps,
            "context": {
                "knowledge_used": knowledge_chunks,
                "tools_considered": [
                    {
                        "tool_id": str(ctx.tool.id),
                        "tool": ctx.tool.name,
                        "operation": ctx.operation.operation_name,
                        "risk_level": ctx.operation.risk_level,
                    }
                    for ctx in skill_context
                ],
            },
        }

        if plan:
            plan.plan_json = plan_payload
            plan.risk_score = risk_score
            plan.confidence_score = confidence_score
            if plan.status in {"rejected", "draft"}:
                plan.approved_at = None
            return plan

        plan = Plan(
            task_id=task.id,
            employee_id=employee.id,
            plan_json=plan_payload,
            risk_score=risk_score,
            confidence_score=confidence_score,
            status="draft",
        )
        db.add(plan)
        return plan

    def validate_plan(
        self,
        *,
        plan: Plan,
        employee: AIEmployee,
        policy: AutonomyPolicy,
        db: Session,
    ) -> PlanValidationResult:
        issues: List[str] = []
        notes: List[str] = []
        steps: Sequence[Dict[str, Any]] = list(plan.plan_json.get("steps", [])) if isinstance(plan.plan_json, dict) else []
        if not steps:
            issues.append("Plan has no structured steps")

        allowed_operations = self._load_allowed_operations(db=db, employee=employee)
        requires_approval_flag = False

        for index, step in enumerate(steps):
            step_type = str(step.get("step_type", "")).upper()
            if step_type not in STEP_TYPES:
                issues.append(f"Step {index + 1} has invalid type {step_type or 'UNKNOWN'}")

            risk = self._normalize_risk(step.get("risk_level"))
            if risk is None:
                issues.append(f"Step {index + 1} missing risk level")

            requires_approval = bool(step.get("requires_approval"))
            requires_approval_flag = requires_approval_flag or requires_approval

            if step_type == "TOOL":
                ref = str(step.get("tool_operation") or "").lower()
                if ref and ref not in allowed_operations:
                    issues.append(f"Step {index + 1} references operation '{ref}' not enabled for employee")

        if employee.killed:
            issues.append("Kill switch is active for this employee")
        permissions = employee.permissions or {}
        if permissions.get("billing_blocked"):
            issues.append("Billing guardrails prevent execution")

        low_risk = (plan.risk_score or 1.0) <= LOW_RISK_THRESHOLD
        high_conf = (plan.confidence_score or 0.0) >= HIGH_CONF_THRESHOLD

        mode = policy.mode or "always_ask"
        policy_allows_auto = self._policy_permits_auto(mode=mode, low_risk=low_risk, high_conf=high_conf)
        auto_approved = policy_allows_auto and not issues and not requires_approval_flag

        status = "approved" if auto_approved else ("rejected" if issues else "draft")
        notes.append(
            "auto_run=allowed" if auto_approved else f"auto_run=blocked (mode={mode}, low_risk={low_risk}, high_conf={high_conf})"
        )

        return PlanValidationResult(
            status=status,
            issues=issues,
            auto_approved=auto_approved,
            policy_mode=mode,
            notes=notes,
            evaluated_at=datetime.utcnow(),
        )

    def _collect_context(self, *, db: Session, employee: AIEmployee) -> Tuple[List[str], List[SkillContext]]:
        knowledge_entries = (
            db.query(EmployeeKnowledge)
            .filter(EmployeeKnowledge.employee_id == employee.id)
            .order_by(EmployeeKnowledge.priority.desc(), EmployeeKnowledge.created_at.desc())
            .limit(3)
            .all()
        )
        knowledge_chunks = [entry.raw_content.strip()[:500] for entry in knowledge_entries if entry.raw_content]

        skill_rows = (
            db.query(EmployeeToolSkill, ToolOperation, ToolDefinition)
            .join(ToolOperation, EmployeeToolSkill.tool_operation_id == ToolOperation.id)
            .join(ToolDefinition, ToolOperation.tool_id == ToolDefinition.id)
            .join(
                EmployeeToolAssignment,
                (EmployeeToolAssignment.employee_id == EmployeeToolSkill.employee_id)
                & (EmployeeToolAssignment.tool_id == ToolOperation.tool_id),
            )
            .filter(EmployeeToolSkill.employee_id == employee.id, EmployeeToolSkill.enabled.is_(True))
            .order_by(ToolDefinition.name.asc(), ToolOperation.operation_name.asc())
            .limit(MAX_TOOL_STEPS)
            .all()
        )
        skill_context = [SkillContext(tool=row[2], operation=row[1], skill=row[0]) for row in skill_rows]
        return knowledge_chunks, skill_context

    def _build_steps(
        self,
        *,
        task: Task,
        employee: AIEmployee,
        knowledge_chunks: Sequence[str],
        skill_context: Sequence[SkillContext],
    ) -> List[Dict[str, Any]]:
        steps: List[Dict[str, Any]] = []
        rationale = self._reasoning.generate_response(
            question=f"How should the {employee.role} approach the task '{task.title}'?",
            context_chunks=list(knowledge_chunks),
        )
        steps.append(
            {
                "step_id": str(uuid4()),
                "step_type": "THINK",
                "description": rationale,
                "risk_level": "low",
                "requires_approval": False,
            }
        )

        for ctx in skill_context:
            operation_ref = f"{ctx.tool.name}:{ctx.operation.operation_name}".lower()
            steps.append(
                {
                    "step_id": str(uuid4()),
                    "step_type": "TOOL",
                    "description": f"Use {ctx.tool.name} to {ctx.operation.description}",
                    "tool_operation": operation_ref,
                    "risk_level": ctx.operation.risk_level.lower(),
                    "requires_approval": bool(
                        ctx.skill.approval_required_override
                        if ctx.skill.approval_required_override is not None
                        else ctx.operation.requires_approval_default
                    ),
                }
            )

        steps.append(
            {
                "step_id": str(uuid4()),
                "step_type": "DRAFT",
                "description": "Compile findings into a structured draft artifact for review.",
                "risk_level": "medium",
                "requires_approval": True,
            }
        )

        return steps

    def _calculate_risk_score(self, steps: Sequence[Dict[str, Any]]) -> float:
        scores = []
        for step in steps:
            risk = self._normalize_risk(step.get("risk_level"))
            if risk is None:
                continue
            scores.append(RISK_LEVEL_SCORES[risk])
        if not scores:
            return RISK_LEVEL_SCORES["medium"]
        return round(sum(scores) / len(scores), 3)

    def _calculate_confidence_score(
        self,
        knowledge_chunks: Sequence[str],
        skill_context: Sequence[SkillContext],
    ) -> float:
        base = 0.55
        base += min(len(knowledge_chunks), 3) * 0.05
        base += min(len(skill_context), 3) * 0.05
        return round(min(0.95, base), 3)

    def _normalize_risk(self, value: Any) -> Optional[str]:
        if not value:
            return None
        normalized = str(value).strip().lower()
        return normalized if normalized in RISK_LEVEL_SCORES else None

    def _load_allowed_operations(self, *, db: Session, employee: AIEmployee) -> Dict[str, bool]:
        rows = (
            db.query(ToolDefinition.name, ToolOperation.operation_name)
            .join(ToolOperation, ToolOperation.tool_id == ToolDefinition.id)
            .join(EmployeeToolSkill, EmployeeToolSkill.tool_operation_id == ToolOperation.id)
            .filter(EmployeeToolSkill.employee_id == employee.id, EmployeeToolSkill.enabled.is_(True))
            .all()
        )
        return {f"{tool}:{operation}".lower(): True for tool, operation in rows}

    def _policy_permits_auto(self, *, mode: str, low_risk: bool, high_conf: bool) -> bool:
        if mode == "auto_future":
            return high_conf
        if mode == "ask_on_exception":
            return high_conf and (low_risk or (not low_risk and high_conf))
        if mode == "ask_on_risk":
            return high_conf and low_risk
        return False
