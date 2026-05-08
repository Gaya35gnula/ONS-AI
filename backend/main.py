from __future__ import annotations

import asyncio
import json
import logging
import os
import traceback
import uuid
from datetime import datetime, timedelta, date
from io import BytesIO
from typing import Any, Dict, List, Optional, Literal, Tuple
from uuid import UUID

from fastapi import Body, Depends, FastAPI, File, Form, HTTPException, Path, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.day13_schema import ensure_day13_schema
from backend.dependencies import get_db
from backend.auth import get_current_user, get_current_org, get_current_workspace, get_request_auth_context
from backend.database import SessionLocal
from backend.drafting_service import DraftingService
from backend.embedding_service import EmbeddingService
from backend.employee_prompts import ALLOWED_ROLES, ROLE_PROMPTS
from backend.knowledge_indexer import index_knowledge_entry, retrieve_knowledge
from backend.reasoning_service import ReasoningService
from backend.speech_service import SpeechService, SpeechSynthesisResult
from backend.security import create_access_token, hash_password, verify_password
from backend.services.knowledge_tool_service import ToolExecutionService, ToolExecutionError
from backend.services.tool_execution_service import ToolExecutionService as ApprovalService
from backend.tenancy import (
    current_workspace_id,
    require_approval_access,
    require_draft_access,
    require_employee_access,
    require_meeting_access,
    require_task_access,
    require_training_profile_access,
    require_trigger_access,
    require_workflow_access,
    require_workflow_run_access,
    require_workspace_access,
)

from backend.models.ai_employee import AIEmployee
from backend.models.approval import Approval
from backend.models.draft import Draft
from backend.models.employee_training_profile import EmployeeTrainingProfile
from backend.models.employee_knowledge import EmployeeKnowledge, EmployeeKnowledgeChunk
from backend.models.execution_log import ExecutionLog
from backend.models.knowledge_source import KnowledgeSource
from backend.models.meeting import Meeting, MeetingLog, MeetingDraftLink
from backend.models.organization import Organization
from backend.models.safety_event import SafetyEvent
from backend.models.role_template import RoleTemplate
from backend.models.task import Task
from backend.models.task_artifact import TaskArtifact
from backend.models.task_decision import TaskDecision
from backend.models.task_log import TaskLog
from backend.models.tool import ToolDefinition, EmployeeToolAssignment, ToolOperation, EmployeeToolSkill
from backend.models.autonomy_policy import AutonomyPolicy
from backend.models.tool_execution import ToolExecutionLog, ToolApprovalRequest
from backend.models.trigger import Trigger, TriggerEvent
from backend.models.user import User
from backend.models.voice import VoiceInteractionLog
from backend.models.workspace import Workspace
from backend.models.workflow import (
    Workflow,
    WorkflowRun,
    WorkflowRunLog,
    WORKFLOW_STATUS_ENABLED,
    WORKFLOW_STATUS_DISABLED,
    WORKFLOW_STEP_TYPES,
    RUN_STATUS_PENDING,
    RUN_STATUS_RUNNING,
    RUN_STATUS_PAUSED,
    RUN_STATUS_COMPLETED,
    RUN_STATUS_STOPPED,
    RUN_STATUS_CANCELLED,
    LOG_STATUS_PENDING,
    LOG_STATUS_COMPLETED,
    LOG_STATUS_WAITING,
    LOG_STATUS_ABORTED,
)
from backend.models.plan import Plan
from backend.planning_service import PlanningService, LOW_RISK_THRESHOLD, HIGH_CONF_THRESHOLD, PlanValidationResult
from backend.services.task_runner import start_background_task_worker
from backend.agent.agent_brain import agent_brain
from backend.api import training_profiles
from backend.api import agent_tasks
from backend.api import nango as nango_api
from backend.api import auth_google
from backend.api import settings as settings_api
from backend.api import billing as billing_api
from backend.api import tools as tools_api
from backend.api import knowledge
from backend.api import employees as employees_api
from backend.api import agent_execution
from backend.api import approvals
from backend.api import audit
from backend.api import stream
from backend.api import tool_config

# Ensure Day 13 schema adjustments are in place
ensure_day13_schema()

app = FastAPI(title="AI Workforce Platform")
import os as _os

_FRONTEND_URL = _os.getenv("FRONTEND_URL", "http://localhost:5173")
_EXTRA_ORIGINS = [o.strip() for o in _os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        _FRONTEND_URL,
        *_EXTRA_ORIGINS,
    ],
    allow_origin_regex=r"https://.*\.(vercel\.app|railway\.app|up\.railway\.app|onrender\.com)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(training_profiles.router)
app.include_router(agent_tasks.router)
app.include_router(auth_google.router)
app.include_router(settings_api.router)
app.include_router(billing_api.router)
app.include_router(employees_api.router)
app.include_router(nango_api.router)
app.include_router(tools_api.router)
app.include_router(tools_api.public_router)
app.include_router(knowledge.router)
app.include_router(knowledge.upload_router)
app.include_router(agent_execution.router)
app.include_router(approvals.router)
app.include_router(audit.router)
app.include_router(stream.router)
app.include_router(tool_config.router)

# Import and register new API routers
try:
    from backend.api import metrics, activity
    app.include_router(metrics.router)
    app.include_router(activity.router)
    print("✅ Metrics and Activity APIs registered")
except Exception as e:
    print(f"⚠️  Warning: Could not register metrics/activity APIs: {e}")

planning_service = PlanningService()
logger = logging.getLogger(__name__)


@app.on_event("startup")
async def start_stale_task_monitor() -> None:
    asyncio.create_task(stale_task_monitor())


@app.on_event("startup")
def start_agent_task_worker() -> None:
    started = start_background_task_worker()
    if started:
        logger.info("Agent task worker started")


class RoleTemplateResponse(BaseModel):
    id: UUID
    name: str
    description: str
    default_behavior_profile: Dict[str, Any]
    default_approval_posture: Literal["always_ask", "ask_on_risk", "ask_on_exception"]
    risk_level: Literal["low", "medium", "high"]
    created_at: Optional[datetime] = None


class AgentRunRequest(BaseModel):
    workspace_id: UUID
    input: Optional[str] = None
    task_id: Optional[UUID] = None
    max_steps: int = Field(default=6, ge=1, le=10)


class AgentRunResponse(BaseModel):
    status: str
    decision: Dict[str, Any]
    plan: Dict[str, Any]
    result: Dict[str, Any]
    evaluation: Dict[str, Any]


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    notes: Optional[str] = None


class ExecutionRetryRequest(BaseModel):
    reason: Optional[str] = None


class MultiAgentRunRequest(BaseModel):
    workspace_id: UUID
    input: str
    employee_ids: List[UUID] = Field(default_factory=list)
    role_targets: List[str] = Field(default_factory=list)
    max_agents: int = Field(default=4, ge=1, le=10)
    max_steps: int = Field(default=6, ge=1, le=10)


class MultiAgentRunResponse(BaseModel):
    status: str
    run_id: str
    input: Optional[str] = None
    delegate_count: Optional[int] = None
    results: List[Dict[str, Any]] = Field(default_factory=list)
    shared_memory: List[Dict[str, Any]] = Field(default_factory=list)
    evaluation: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None


def parse_optional_uuid(value: Any) -> Optional[UUID]:
    if value is None:
        return None
    candidate = str(value).strip()
    if not candidate:
        return None
    try:
        return UUID(candidate)
    except (TypeError, ValueError):
        return None


@app.get("/")
def root_status() -> Dict[str, str]:
    return {"status": "ok", "message": "AI Workforce backend is running"}


@app.get("/tools/{tool}/oauth/connect")
def oauth_connect(
    tool: str,
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, str]:
    return {
        "tool": tool,
        "message": "OAuth flow placeholder",
    }


@app.post("/system/orchestrator-run")
def orchestrator_run_once_endpoint(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return {"status": "ok", "message": "Orchestrator consolidated into agent brain"}


@app.get("/system/orchestrator-health")
def orchestrator_health_endpoint(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return {"status": "healthy", "engine": "agent_brain"}


@app.get("/role-templates", response_model=List[RoleTemplateResponse])
def list_role_templates(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[RoleTemplateResponse]:
    templates = db.query(RoleTemplate).order_by(RoleTemplate.name.asc()).all()
    return [RoleTemplateResponse(**serialize_role_template(template)) for template in templates]


@app.get("/role-templates/{template_id}", response_model=RoleTemplateResponse)
def get_role_template(
    template_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoleTemplateResponse:
    template = db.query(RoleTemplate).filter(RoleTemplate.id == template_id).one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Role template not found")
    return RoleTemplateResponse(**serialize_role_template(template))


@app.get("/knowledge-sources")
def list_knowledge_sources(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    sources = (
        db.query(KnowledgeSource)
        .filter(KnowledgeSource.org_id == org_id)
        .order_by(KnowledgeSource.created_at.desc())
        .all()
    )
    return [serialize_knowledge_source(source) for source in sources]


@app.get("/knowledge-sources/{source_id}")
def get_knowledge_source(
    source_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    source = load_knowledge_source(source_id, org_id, db)
    return serialize_knowledge_source(source)


@app.post("/knowledge-sources", status_code=status.HTTP_201_CREATED)
def create_knowledge_source(
    payload: Dict[str, Any] = Body(default_factory=dict),
    source_type: Optional[str] = None,
    source_uri: Optional[str] = None,
    version: Optional[str] = None,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    resolved_type = str(payload.get("type") or source_type or "").strip()
    resolved_uri = str(payload.get("source_uri") or source_uri or "").strip()
    resolved_version = payload.get("version") or version

    if not resolved_type or not resolved_uri:
        raise HTTPException(status_code=400, detail="type and source_uri are required")

    source = register_knowledge_source(
        db=db,
        org_id=org_id,
        source_type=resolved_type,
        source_uri=resolved_uri,
        version=str(resolved_version).strip() if resolved_version is not None else None,
    )
    db.commit()
    db.refresh(source)
    return serialize_knowledge_source(source)


@app.delete("/knowledge-sources/{source_id}")
def delete_knowledge_source(
    source_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, str]:
    org_id = UUID(auth["org_id"])
    source = load_knowledge_source(source_id, org_id, db)
    db.delete(source)
    db.commit()
    return {"status": "deleted"}

DRAFT_STATUS = "draft"
DOCUMENT_KNOWLEDGE_TYPE = "document"
GUIDED_KNOWLEDGE_TYPE = "guided_input"
INTERVIEW_KNOWLEDGE_TYPE = "interview_summary"
TEMPLATE_KNOWLEDGE_TYPE = "template"
KNOWLEDGE_USAGE_ENABLED = True
KNOWLEDGE_SOURCE_TYPES = {"pdf", "doc", "url", "wiki"}
KNOWLEDGE_SOURCE_DEFAULTS = {
    DOCUMENT_KNOWLEDGE_TYPE: "pdf",
    GUIDED_KNOWLEDGE_TYPE: "wiki",
    INTERVIEW_KNOWLEDGE_TYPE: "doc",
    TEMPLATE_KNOWLEDGE_TYPE: "doc",
}
KNOWLEDGE_SOURCE_TYPE_TO_ENTRY = {
    "pdf": DOCUMENT_KNOWLEDGE_TYPE,
    "doc": DOCUMENT_KNOWLEDGE_TYPE,
    "url": DOCUMENT_KNOWLEDGE_TYPE,
    "wiki": GUIDED_KNOWLEDGE_TYPE,
}
TOOL_EXECUTION_ENABLED = True  
RAG_ENABLED_DEFAULT = True
VALID_TOOL_RISK_LEVELS = {"low", "medium", "high"}
RISK_SORT_ORDER = {"low": 0, "medium": 1, "high": 2}
ALLOWED_DRAFT_TYPES = {"email_draft", "report_draft", "document_draft", "summary_draft"}
DRAFT_STATUS_VALUES = {"draft", "approved", "rejected"}
DRAFT_TRIGGER_VALUES = {"manual_request", "workflow_step", "approval_followup"}
RUNTIME_STATE_VALUES = {"idle", "active", "waiting", "blocked", "paused", "killed"}
TASK_STATUS_VALUES = {
    "idle",
    "pending",
    "planning",
    "running",
    "working",
    "waiting",
    "waiting_for_subtask",
    "approval_required",
    "completed",
    "failed",
}
TASK_PRIORITY_VALUES = {"low", "medium", "high"}
TASK_DECISION_VALUES = {"run_workflow", "wait", "ask_question", "request_approval"}
TASK_DECISION_CONFIDENCE_VALUES = {"low", "medium", "high"}
VOICE_BLOCKED_INTENTS = {"approval", "confirmation", "final_decision"}
VOICE_ALLOWED_AUDIO_MIME_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp3",
    "audio/ogg",
    "audio/webm",
    "audio/m4a",
}
STALE_WORKING_MINUTES = 10
STALE_APPROVAL_HOURS = 24
STALE_MONITOR_INTERVAL_SECONDS = 60
MEETING_PREP_HEADINGS = {
    "talking points": "talking_points",
    "questions": "questions",
    "risks": "risks",
}
MEETING_NOTES_HEADINGS = {
    "discussion points": "discussion_points",
    "reported decisions": "reported_decisions",
    "open questions": "open_questions",
}
MEETING_SUMMARY_HEADINGS = {
    "summary": "summary",
    "action items": "action_items",
}

AUTONOMY_MODE_VALUES = {
    "always_ask",
    "ask_on_risk",
    "ask_on_exception",
    "auto_future",
}

try:  # Optional dependency for PDF parsing
    from PyPDF2 import PdfReader  # type: ignore import-not-found
except Exception:  # pragma: no cover - optional dependency is missing
    PdfReader = None


class TeamMemberInput(BaseModel):
    member_name: str
    member_email: Optional[str] = None
    member_job_title: Optional[str] = None


class EmployeeCreateRequest(BaseModel):
    workspace_id: Optional[UUID] = None
    name: Optional[str] = None
    training_profile_id: Optional[UUID] = None
    role: Optional[str] = None
    system_prompt: Optional[str] = None
    autonomy_level: Optional[str] = None
    tools: List[str] = Field(default_factory=list)
    knowledge_sources: List[str] = Field(default_factory=list)
    instructions: Optional[str] = None
    personality: Optional[str] = None
    department: Optional[str] = None
    job_level: Optional[str] = None
    team_members: List[TeamMemberInput] = Field(default_factory=list)


class GuidedOnboardingRequest(BaseModel):
    title: Optional[str] = None
    responsibilities: str
    boundaries: str
    preferred_tools: str
    risk_tolerance: str


class InterviewKnowledgeRequest(BaseModel):
    title: Optional[str] = None
    transcript: str
    summary: Optional[str] = None


class TemplateKnowledgeRequest(BaseModel):
    title: Optional[str] = None


class KnowledgeSourceCreateRequest(BaseModel):
    type: Literal["pdf", "doc", "url", "wiki"]
    source_uri: str
    version: Optional[str] = None


class KnowledgeAttachmentRequest(BaseModel):
    knowledge_source_id: UUID
    priority: Optional[int] = 0


class ThinkRequest(BaseModel):
    question: str
    task_id: Optional[UUID] = None
    workflow_run_id: Optional[UUID] = None
    limit: int = Field(default=3, ge=1, le=5)


class DraftCreateRequest(BaseModel):
    draft_type: Literal["email_draft", "report_draft", "document_draft", "summary_draft"]
    instructions: str
    title: Optional[str] = None
    tone: Optional[str] = None
    audience: Optional[str] = None
    task_id: Optional[UUID] = None
    approval_request_id: Optional[UUID] = None
    trigger: Literal["manual_request", "workflow_step", "approval_followup"] = "manual_request"
    context_notes: List[str] = Field(default_factory=list, max_items=5)


class DraftUpdateRequest(BaseModel):
    content: str


class DraftDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    notes: Optional[str] = None


class ToolDefinitionRequest(BaseModel):
    name: str
    description: str
    allowed_operations: List[str] = Field(default_factory=list)
    blocked_operations: List[str] = Field(default_factory=list)
    risk_level: str
    approval_required: bool = False
    executor_key: Optional[str] = None


class ToolAssignmentRequest(BaseModel):
    tool_id: UUID


class ToolSuggestionRequest(BaseModel):
    task_description: str


class ToolExecutionRequest(BaseModel):
    operation: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    justification: Optional[str] = None


class EmployeeToolSkillRequest(BaseModel):
    tool_operation_id: UUID
    enabled: bool = True
    approval_required_override: Optional[bool] = None
    max_actions_per_day: Optional[int] = Field(default=None, ge=1, le=1000)
    notes: Optional[str] = Field(default=None, max_length=500)

    @validator("notes")
    def normalize_notes(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AutonomyPolicyRequest(BaseModel):
    mode: Literal["always_ask", "ask_on_risk", "ask_on_exception", "auto_future"] = "always_ask"
    max_actions_per_window: Optional[int] = Field(default=None, ge=1, le=1000)
    requires_artifact: bool = True


class AutonomyPolicyResponse(BaseModel):
    employee_id: UUID
    mode: Literal["always_ask", "ask_on_risk", "ask_on_exception", "auto_future"]
    max_actions_per_window: Optional[int] = None
    requires_artifact: bool
    created_at: Optional[datetime] = None


class ToolApprovalDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    notes: Optional[str] = None


class TriggerCreateRequest(BaseModel):
    type: Literal["time", "event", "manual"]
    condition: str
    task_id: Optional[UUID] = None
    enabled: bool = True


class VoiceSynthesisRequest(BaseModel):
    text: str
    voice: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    session_id: Optional[str] = None
    task_id: Optional[str] = None
    workflow_run_id: Optional[str] = None


class MeetingCreateRequest(BaseModel):
    title: str
    employee_id: UUID
    scheduled_for: Optional[datetime] = None
    participants: List[str] = Field(default_factory=list, max_items=20)
    agenda: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class MeetingUpdateRequest(BaseModel):
    title: Optional[str] = None
    scheduled_for: Optional[datetime] = None
    participants: Optional[List[str]] = Field(default=None, max_items=20)
    agenda: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class MeetingPrepRequest(BaseModel):
    focus_questions: List[str] = Field(default_factory=list, max_items=5)
    additional_context: Optional[str] = None


class MeetingNotesRequest(BaseModel):
    notes: str
    source_label: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class MeetingSummarizeRequest(BaseModel):
    include_followup: bool = True
    followup_subject: Optional[str] = None
    audience: Optional[str] = None
    tone: Optional[str] = None


class WorkflowCreateMinimal(BaseModel):
    name: str
    description: str
    employee_id: UUID
    steps: List[Dict[str, Any]] = Field(default_factory=list)


class TaskCreateMinimal(BaseModel):
    title: str
    description: str
    employee_id: UUID
    workflow_id: Optional[UUID] = None
    task_type: Optional[str] = Field(default="general")

    @validator("task_type")
    def validate_task_type(cls, value: Optional[str]) -> str:
        allowed = {"general", "missing_info", "approval_needed", "tool_failure"}
        cleaned = (value or "general").strip()
        if cleaned not in allowed:
            raise ValueError(f"task_type must be one of {sorted(allowed)}")
        return cleaned


class TriggerCreateMinimal(BaseModel):
    employee_id: UUID
    type: str
    condition: str
    task_id: Optional[UUID] = None
    enabled: bool = True
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ResumePayload(BaseModel):
    note: Optional[str] = None
    condition: Optional[str] = None
    approval: Optional[Literal["approve", "reject"]] = None


class TaskCreateRequest(BaseModel):
    title: str
    description: str
    priority: Literal["low", "medium", "high"] = "medium"
    status: Literal["idle", "planning", "working", "waiting", "approval_required", "completed", "failed"] = "planning"
    workflow_id: Optional[UUID] = None


class TaskAdvanceRequest(BaseModel):
    decision_type: Optional[Literal["run_workflow", "wait", "ask_question", "request_approval"]] = None
    reason: Optional[str] = None

    @validator("reason")
    def normalize_reason(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        return cleaned


class TaskResumeRequest(BaseModel):
    condition: str
    note: Optional[str] = None

    @validator("condition")
    def validate_condition(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("condition is required to resume a task")
        return cleaned

    @validator("note")
    def normalize_note(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class WorkflowStepDefinition(BaseModel):
    step_type: Literal["THINK", "ASK", "TOOL", "DRAFT", "STOP"]
    title: Optional[str] = None
    instructions: Optional[str] = None
    ask_prompt: Optional[str] = None
    tool_id: Optional[UUID] = None
    tool_operation: Optional[str] = None
    tool_parameters: Dict[str, Any] = Field(default_factory=dict)
    draft_type: Optional[Literal["email_draft", "report_draft", "document_draft", "summary_draft"]] = None
    draft_title: Optional[str] = None
    tone: Optional[str] = None
    audience: Optional[str] = None
    context_notes: List[str] = Field(default_factory=list, max_items=5)

    @validator("step_type")
    def normalize_step_type(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in WORKFLOW_STEP_TYPES:
            raise ValueError("Invalid workflow step type")
        return normalized

    @validator("tool_parameters", pre=True, always=True)
    def ensure_parameters_dict(cls, value: Any) -> Dict[str, Any]:
        if value is None:
            return {}
        if isinstance(value, dict):
            return value
        raise ValueError("tool_parameters must be an object")

    @validator("context_notes", each_item=True)
    def normalize_context_notes(cls, value: str) -> str:
        return value.strip()


class WorkflowCreateRequest(BaseModel):
    name: str
    description: str
    steps: List[WorkflowStepDefinition]
    status: Literal["enabled", "disabled"] = WORKFLOW_STATUS_ENABLED


class WorkflowRunLaunchRequest(BaseModel):
    run_name: Optional[str] = None
    notes: List[str] = Field(default_factory=list, max_items=10)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class WorkflowRunResumeRequest(BaseModel):
    response: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


def serialize_employee(employee: AIEmployee) -> Dict[str, Any]:
    return {
        "id": str(employee.id),
        "org_id": str(employee.org_id),
        "workspace_id": str(employee.workspace_id) if employee.workspace_id else None,
        "name": employee.name,
        "role": employee.role,
        "system_prompt": employee.system_prompt,
        "training_profile_id": str(employee.training_profile_id) if employee.training_profile_id else None,
        "status": employee.status,
        "runtime_state": employee.runtime_state,
        "killed": bool(employee.killed),
        "role_template_id": str(employee.role_template_id) if employee.role_template_id else None,
        "last_action_at": employee.last_action_at.isoformat() if employee.last_action_at else None,
        "current_focus": employee.current_focus,
        "permissions": employee.permissions or {},
        "tools": employee.tools or [],
        "created_at": employee.created_at.isoformat() if employee.created_at else None,
        "health_summary": {
            "actions": employee.health_actions,
            "waits": employee.health_waits,
            "failures": employee.health_failures,
        },
    }


def serialize_role_template(template: RoleTemplate) -> Dict[str, Any]:
    return {
        "id": str(template.id),
        "name": template.name,
        "description": template.description,
        "default_behavior_profile": template.default_behavior_profile,
        "default_approval_posture": template.default_approval_posture,
        "risk_level": template.risk_level,
        "created_at": template.created_at.isoformat() if template.created_at else None,
    }


def serialize_task(task: Task) -> Dict[str, Any]:
    return {
        "id": str(task.id),
        "employee_id": str(task.employee_id),
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "wait_reason": task.wait_reason,
        "wait_condition": task.wait_condition,
        "blocked_at": task.blocked_at.isoformat() if task.blocked_at else None,
        "workflow_id": str(task.workflow_id) if task.workflow_id else None,
        "created_at": task.created_at.isoformat() if task.created_at else None,
    }


def serialize_task_decision(decision: TaskDecision) -> Dict[str, Any]:
    return {
        "id": str(decision.id),
        "task_id": str(decision.task_id),
        "employee_id": str(decision.employee_id),
        "decision_type": decision.decision_type,
        "reason": decision.reason,
        "confidence": decision.confidence,
        "decided_at": decision.decided_at.isoformat() if decision.decided_at else None,
    }


def serialize_plan(plan: Plan) -> Dict[str, Any]:
    payload = plan.plan_json if isinstance(plan.plan_json, dict) else {}
    return {
        "id": str(plan.id),
        "task_id": str(plan.task_id),
        "employee_id": str(plan.employee_id),
        "status": plan.status,
        "risk_score": plan.risk_score,
        "confidence_score": plan.confidence_score,
        "created_at": plan.created_at.isoformat() if plan.created_at else None,
        "approved_at": plan.approved_at.isoformat() if plan.approved_at else None,
        "plan": payload,
    }


def _apply_plan_validation(plan: Plan, validation: PlanValidationResult) -> None:
    payload = plan.plan_json if isinstance(plan.plan_json, dict) else {}
    payload["validation"] = validation.to_dict()
    plan.plan_json = payload
    plan.status = validation.status
    if validation.status == "approved":
        plan.approved_at = validation.evaluated_at
    else:
        plan.approved_at = None


def ensure_plan_state(*, db: Session, task: Task, employee: AIEmployee) -> Plan:
    plan = planning_service.generate_plan(db=db, task=task, employee=employee)
    if plan.status in {"executing", "completed"}:
        return plan

    policy = ensure_autonomy_policy_record(db, employee.id)
    validation = planning_service.validate_plan(plan=plan, employee=employee, policy=policy, db=db)
    _apply_plan_validation(plan, validation)
    db.add(plan)
    return plan


def stamp_plan_lifecycle(plan: Plan, marker: str) -> None:
    payload = plan.plan_json if isinstance(plan.plan_json, dict) else {}
    lifecycle = payload.setdefault("lifecycle", {})
    lifecycle[marker] = datetime.utcnow().isoformat()
    plan.plan_json = payload


def _mark_plan_auto_approved(plan: Plan, mode: str) -> None:
    payload = plan.plan_json if isinstance(plan.plan_json, dict) else {}
    validation = payload.setdefault("validation", {})
    notes = list(validation.get("notes", []))
    notes.append(f"auto-approved via {mode}")
    validation["notes"] = notes
    validation["auto_approved"] = True
    validation["status"] = "approved"
    validation["evaluated_at"] = datetime.utcnow().isoformat()
    plan.plan_json = payload


def plan_allows_execution(*, plan: Plan, policy: AutonomyPolicy) -> Tuple[bool, str, str]:
    if plan.status == "rejected":
        return False, "Plan rejected during validation", "blocked"
    if plan.status in {"approved", "executing", "completed"}:
        return True, "", plan.status

    low_risk = (plan.risk_score or 1.0) <= LOW_RISK_THRESHOLD
    high_conf = (plan.confidence_score or 0.0) >= HIGH_CONF_THRESHOLD
    auto_candidate = low_risk and high_conf
    mode = (policy.mode or "always_ask").lower()

    if not auto_candidate:
        return False, "Plan requires human approval based on risk and confidence", "approval_required"

    if mode == "always_ask":
        return False, "Policy requires explicit approval for every plan", "approval_required"
    if mode == "ask_on_risk" and not low_risk:
        return False, "Risk exceeds policy threshold", "approval_required"

    if mode in {"ask_on_exception", "auto_future", "ask_on_risk"}:
        plan.status = "approved"
        plan.approved_at = datetime.utcnow()
        _mark_plan_auto_approved(plan, mode)
        stamp_plan_lifecycle(plan, "auto_approved_at")
        return True, "", plan.status

    return False, "Plan requires human approval", "approval_required"


def handle_plan_gate_failure(
    *,
    db: Session,
    task: Task,
    employee: AIEmployee,
    plan: Plan,
    org_id: UUID,
    reason: str,
    enforced_status: str,
) -> Dict[str, Any]:
    approval: Optional[Approval] = None
    if enforced_status == "blocked":
        update_task_status(task, "blocked")
        employee.runtime_state = "blocked"
        artifact = record_artifact(
            db,
            task=task,
            employee=employee,
            org_id=org_id,
            artifact_type="status_note",
            content=reason,
            metadata={"plan_id": str(plan.id)},
        )
        record_task_log(db, task, "plan_rejected", {"plan_id": str(plan.id), "reason": reason})
    else:
        update_task_status(task, "approval_required")
        employee.runtime_state = "waiting"
        approval = create_approval(db, task)
        artifact = record_artifact(
            db,
            task=task,
            employee=employee,
            org_id=org_id,
            artifact_type="approval_request",
            content=reason,
            metadata={"plan_id": str(plan.id), "approval_id": str(approval.id)},
        )
        record_task_log(db, task, "plan_waiting_approval", {"plan_id": str(plan.id), "reason": reason})

    stamp_plan_lifecycle(plan, f"{enforced_status}_at")
    db.add(task)
    db.add(employee)
    db.add(plan)
    db.commit()
    db.refresh(task)
    db.refresh(employee)
    db.refresh(plan)
    db.refresh(artifact)

    response: Dict[str, Any] = {
        "task_id": str(task.id),
        "plan_id": str(plan.id),
        "plan_status": plan.status,
        "status": task.status,
        "reason": reason,
    }
    if approval:
        response["approval_id"] = str(approval.id)
    return response


def serialize_knowledge(entry: EmployeeKnowledge, source: Optional[KnowledgeSource] = None) -> Dict[str, Any]:
    metadata = dict(entry.metadata_store or {})
    payload = {
        "id": str(entry.id),
        "employee_id": str(entry.employee_id),
        "org_id": str(entry.org_id),
        "type": entry.type,
        "title": entry.title,
        "raw_content": entry.raw_content,
        "metadata": metadata,
        "knowledge_source_id": str(entry.knowledge_source_id) if entry.knowledge_source_id else None,
        "priority": entry.priority,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
        "last_retrieved_at": metadata.get("last_retrieved_at"),
    }
    if source:
        payload["source"] = serialize_knowledge_source(source)
    return payload


def serialize_knowledge_source(source: KnowledgeSource) -> Dict[str, Any]:
    return {
        "id": str(source.id),
        "org_id": str(source.org_id),
        "type": source.type,
        "source_uri": source.source_uri,
        "version": source.version,
        "created_at": source.created_at.isoformat() if source.created_at else None,
    }


def normalize_source_type(source_type: str) -> str:
    normalized = source_type.strip().lower()
    if normalized not in KNOWLEDGE_SOURCE_TYPES:
        raise HTTPException(status_code=400, detail="Invalid knowledge source type")
    return normalized


def register_knowledge_source(
    *,
    db: Session,
    org_id: UUID,
    source_type: str,
    source_uri: str,
    version: Optional[str] = None,
) -> KnowledgeSource:
    normalized_type = normalize_source_type(source_type)
    uri = source_uri.strip()
    if not uri:
        raise HTTPException(status_code=400, detail="source_uri is required")
    record = KnowledgeSource(
        org_id=org_id,
        type=normalized_type,
        source_uri=uri,
        version=version.strip() if version and version.strip() else None,
    )
    db.add(record)
    db.flush()
    return record


def load_knowledge_source(source_id: UUID, org_id: UUID, db: Session) -> KnowledgeSource:
    source = (
        db.query(KnowledgeSource)
        .filter(KnowledgeSource.id == source_id, KnowledgeSource.org_id == org_id)
        .one_or_none()
    )
    if not source:
        raise HTTPException(status_code=404, detail="Knowledge source not found")
    return source


def resolve_source_type_for_entry(knowledge_type: str) -> str:
    return KNOWLEDGE_SOURCE_DEFAULTS.get(knowledge_type, "doc")


def resolve_entry_type_for_source(source_type: str) -> str:
    normalized = source_type.strip().lower()
    return KNOWLEDGE_SOURCE_TYPE_TO_ENTRY.get(normalized, DOCUMENT_KNOWLEDGE_TYPE)


def normalize_priority(value: Optional[int]) -> int:
    if value is None:
        return 0
    if value < 0:
        return 0
    return value


def serialize_tool(tool: ToolDefinition) -> Dict[str, Any]:
    return {
        "id": str(tool.id),
        "name": tool.name,
        "description": tool.description,
        "allowed_operations": tool.allowed_operations or [],
        "blocked_operations": tool.blocked_operations or [],
        "risk_level": tool.risk_level,
        "approval_required": bool(tool.approval_required),
        "executor_key": tool.executor_key,
    }


def normalize_autonomy_mode(value: str) -> str:
    normalized = value.strip().lower()
    if normalized not in AUTONOMY_MODE_VALUES:
        raise HTTPException(status_code=400, detail="Autonomy mode is not supported")
    return normalized


def serialize_autonomy_policy(policy: AutonomyPolicy) -> Dict[str, Any]:
    return {
        "employee_id": str(policy.employee_id),
        "mode": policy.mode,
        "max_actions_per_window": policy.max_actions_per_window,
        "requires_artifact": bool(policy.requires_artifact),
        "created_at": policy.created_at.isoformat() if policy.created_at else None,
    }


def ensure_autonomy_policy_record(db: Session, employee_id: UUID) -> AutonomyPolicy:
    policy = (
        db.query(AutonomyPolicy)
        .filter(AutonomyPolicy.employee_id == employee_id)
        .first()
    )
    if policy:
        return policy
    policy = AutonomyPolicy(
        employee_id=employee_id,
        mode="always_ask",
        requires_artifact=True,
    )
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy


def risk_sort_key(value: Optional[str]) -> int:
    normalized = (value or "medium").strip().lower()
    return RISK_SORT_ORDER.get(normalized, RISK_SORT_ORDER["medium"])


def serialize_tool_operation(operation: ToolOperation) -> Dict[str, Any]:
    return {
        "id": str(operation.id),
        "tool_id": str(operation.tool_id),
        "operation_name": operation.operation_name,
        "description": operation.description,
        "risk_level": operation.risk_level,
        "requires_approval_default": bool(operation.requires_approval_default),
        "is_reversible": bool(operation.is_reversible),
        "is_read_only": bool(operation.is_read_only),
        "created_at": operation.created_at.isoformat() if operation.created_at else None,
    }


def build_operation_skill_entry(
    *,
    operation: ToolOperation,
    skill: Optional[EmployeeToolSkill],
) -> Dict[str, Any]:
    approval_override = skill.approval_required_override if skill else None
    approval_required = approval_override if approval_override is not None else bool(operation.requires_approval_default)
    return {
        "tool_operation_id": str(operation.id),
        "operation_name": operation.operation_name,
        "description": operation.description,
        "risk_level": operation.risk_level,
        "is_read_only": bool(operation.is_read_only),
        "is_reversible": bool(operation.is_reversible),
        "requires_approval_default": bool(operation.requires_approval_default),
        "approval_required_override": approval_override,
        "approval_required": bool(approval_required),
        "skill_id": str(skill.id) if skill else None,
        "enabled": bool(skill.enabled) if skill else False,
        "max_actions_per_day": skill.max_actions_per_day if skill else None,
        "notes": skill.notes if skill else None,
    }


def serialize_tool_execution_log(log_entry: ToolExecutionLog) -> Dict[str, Any]:
    return {
        "id": str(log_entry.id),
        "employee_id": str(log_entry.employee_id),
        "org_id": str(log_entry.org_id),
        "tool_id": str(log_entry.tool_id),
        "tool_name": log_entry.tool_name,
        "risk_level": log_entry.risk_level,
        "approval_required": bool(log_entry.approval_required),
        "status": log_entry.status,
        "operation": log_entry.operation,
        "input_params": log_entry.input_params or {},
        "result_summary": log_entry.result_summary,
        "result_payload": log_entry.result_payload or {},
        "approval_request_id": str(log_entry.approval_request_id)
        if log_entry.approval_request_id
        else None,
        "created_at": log_entry.created_at.isoformat() if log_entry.created_at else None,
    }


def serialize_tool_approval(approval: ToolApprovalRequest) -> Dict[str, Any]:
    return {
        "id": str(approval.id),
        "employee_id": str(approval.employee_id),
        "org_id": str(approval.org_id),
        "tool_id": str(approval.tool_id),
        "tool_name": approval.tool_name,
        "operation": approval.operation,
        "action_description": approval.action_description,
        "risk_level": approval.risk_level,
        "parameters": approval.parameters or {},
        "status": approval.status,
        "requested_at": approval.requested_at.isoformat() if approval.requested_at else None,
        "decided_at": approval.decided_at.isoformat() if approval.decided_at else None,
        "decided_by": str(approval.decided_by) if approval.decided_by else None,
    }


def serialize_trigger(trigger: Trigger) -> Dict[str, Any]:
    return {
        "id": str(trigger.id),
        "employee_id": str(trigger.employee_id),
        "org_id": str(trigger.org_id),
        "type": trigger.type,
        "condition": trigger.condition,
        "task_id": str(trigger.task_id) if trigger.task_id else None,
        "enabled": bool(trigger.enabled),
        "metadata": trigger.metadata_store or {},
        "created_at": trigger.created_at.isoformat() if trigger.created_at else None,
    }


def serialize_trigger_event(event: TriggerEvent) -> Dict[str, Any]:
    return {
        "id": str(event.id),
        "trigger_id": str(event.trigger_id),
        "employee_id": str(event.employee_id),
        "org_id": str(event.org_id),
        "fired_at": event.fired_at.isoformat() if event.fired_at else None,
        "fired_by_user_id": str(event.fired_by_user_id) if event.fired_by_user_id else None,
        "metadata": event.metadata_store or {},
    }


def serialize_draft(draft: Draft) -> Dict[str, Any]:
    metadata = draft.metadata_store or {}
    return {
        "id": str(draft.id),
        "org_id": str(draft.org_id),
        "employee_id": str(draft.employee_id),
        "task_id": str(draft.task_id) if draft.task_id else None,
        "approval_request_id": str(draft.approval_request_id) if draft.approval_request_id else None,
        "draft_type": draft.draft_type,
        "title": draft.title,
        "content": draft.content,
        "status": draft.status,
        "trigger": draft.trigger,
        "metadata": metadata,
        "created_by_user_id": str(draft.created_by_user_id) if draft.created_by_user_id else None,
        "reviewed_by_user_id": str(draft.reviewed_by_user_id) if draft.reviewed_by_user_id else None,
        "review_notes": draft.review_notes,
        "requested_feedback": draft.requested_feedback,
        "created_at": draft.created_at.isoformat() if draft.created_at else None,
        "updated_at": draft.updated_at.isoformat() if draft.updated_at else None,
        "reviewed_at": draft.reviewed_at.isoformat() if draft.reviewed_at else None,
    }


def normalize_participants(participants: Optional[List[str]]) -> List[str]:
    if not participants:
        return []
    normalized: List[str] = []
    for entry in participants:
        text = str(entry).strip()
        if not text:
            continue
        normalized.append(text)
        if len(normalized) >= 20:
            break
    return normalized


def serialize_meeting(
    meeting: Meeting,
    *,
    drafts: Optional[List[Draft]] = None,
) -> Dict[str, Any]:
    return {
        "id": str(meeting.id),
        "org_id": str(meeting.org_id),
        "employee_id": str(meeting.employee_id),
        "title": meeting.title,
        "scheduled_for": meeting.scheduled_for.isoformat() if meeting.scheduled_for else None,
        "participants": meeting.participants or [],
        "agenda": meeting.agenda,
        "raw_notes": meeting.raw_notes,
        "transcript": meeting.transcript,
        "summary": meeting.summary,
        "action_items": meeting.action_items or [],
        "metadata": meeting.metadata_store or {},
        "created_by_user_id": str(meeting.created_by_user_id),
        "updated_by_user_id": str(meeting.updated_by_user_id) if meeting.updated_by_user_id else None,
        "created_at": meeting.created_at.isoformat() if meeting.created_at else None,
        "updated_at": meeting.updated_at.isoformat() if meeting.updated_at else None,
        "drafts": [serialize_draft(draft) for draft in drafts] if drafts else [],
    }


def serialize_meeting_log(log_entry: MeetingLog) -> Dict[str, Any]:
    return {
        "id": str(log_entry.id),
        "meeting_id": str(log_entry.meeting_id),
        "org_id": str(log_entry.org_id),
        "employee_id": str(log_entry.employee_id),
        "initiated_by_user_id": str(log_entry.initiated_by_user_id),
        "event_type": log_entry.event_type,
        "payload": log_entry.payload or {},
        "created_at": log_entry.created_at.isoformat() if log_entry.created_at else None,
    }


def record_meeting_log(
    *,
    db: Session,
    meeting: Meeting,
    initiated_by_user_id: UUID,
    event_type: str,
    payload: Optional[Dict[str, Any]] = None,
) -> MeetingLog:
    log_entry = MeetingLog(
        meeting_id=meeting.id,
        org_id=meeting.org_id,
        employee_id=meeting.employee_id,
        initiated_by_user_id=initiated_by_user_id,
        event_type=event_type,
        payload=payload or {},
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)
    return log_entry


def get_meeting_drafts(db: Session, meeting: Meeting) -> List[Draft]:
    links = (
        db.query(MeetingDraftLink)
        .filter(MeetingDraftLink.meeting_id == meeting.id)
        .all()
    )
    if not links:
        return []
    draft_ids = [link.draft_id for link in links]
    drafts = (
        db.query(Draft)
        .filter(Draft.id.in_(draft_ids))
        .order_by(Draft.created_at.asc())
        .all()
    )
    return drafts


def _split_structured_output(text: str, heading_map: Dict[str, str]) -> Dict[str, List[str]]:
    structured: Dict[str, List[str]] = {value: [] for value in heading_map.values()}
    current_key: Optional[str] = None
    normalized_map = {key.lower(): value for key, value in heading_map.items()}

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        heading_candidate = line.rstrip(":").lower()
        if heading_candidate in normalized_map:
            current_key = normalized_map[heading_candidate]
            continue

        content = line.lstrip("-• ").strip()
        if not content:
            continue

        if current_key:
            structured[current_key].append(content)

    return structured


def _fallback_bullets_from_text(text: str, limit: int = 5) -> List[str]:
    sentences = [segment.strip() for segment in text.replace("\n", " ").split(".")]
    bullets: List[str] = []
    for sentence in sentences:
        cleaned = sentence.strip()
        if not cleaned:
            continue
        bullets.append(cleaned)
        if len(bullets) >= limit:
            break
    return bullets


def parse_action_items(items: List[str]) -> List[Dict[str, Optional[str]]]:
    parsed: List[Dict[str, Optional[str]]] = []
    for item in items:
        text = item.strip()
        if not text:
            continue
        owner: Optional[str] = None
        description = text
        lowered = text.lower()
        if "owner:" in lowered:
            idx = lowered.index("owner:")
            owner_segment = item[idx + len("owner:"):].strip()
            owner = owner_segment.split()[0].strip(",;.") if owner_segment else None
            description = item[:idx].strip().rstrip("-:, ")
        elif " - " in text:
            possible_owner, possible_task = text.split(" - ", 1)
            if "@" in possible_owner or " " not in possible_owner.strip():
                owner = possible_owner.strip()
                description = possible_task.strip()
        if not description.lower().startswith("suggested"):
            description = f"Suggested: {description}" if description else "Suggested action"
        parsed.append({
            "description": description,
            "owner": owner,
            "status": "pending",
        })
    return parsed


def _merge_action_items(existing: Optional[List[Dict[str, Any]]], new_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    base = existing or []
    seen = {item.get("description") for item in base}
    for item in new_items:
        if item.get("description") in seen:
            continue
        base.append(item)
    return base


def build_meeting_context_chunks(meeting: Meeting, additional_context: Optional[str] = None) -> List[str]:
    context: List[str] = []
    if meeting.agenda:
        context.append(f"Agenda:\n{meeting.agenda}")
    if meeting.raw_notes:
        context.append(f"Notes so far:\n{meeting.raw_notes}")
    if meeting.summary:
        context.append(f"Previous summary:\n{meeting.summary}")
    if meeting.action_items:
        items_text = "\n".join(
            f"- {item.get('description')}" for item in meeting.action_items if item.get("description")
        )
        if items_text:
            context.append(f"Existing action items:\n{items_text}")
    if additional_context:
        context.append(additional_context)
    return context


def generate_meeting_prep_guidance(
    *,
    meeting: Meeting,
    employee: AIEmployee,
    org_id: UUID,
    db: Session,
    focus_questions: List[str],
    additional_context: Optional[str],
) -> Dict[str, Any]:
    embedding_service = get_embedding_service()
    ensure_employee_knowledge_indexed(db, embedding_service, employee)

    agenda_prompt = meeting.agenda or "Meeting agenda was not provided."
    focus_prompt = "\n".join(focus_questions) if focus_questions else ""

    retrieved = retrieve_knowledge(
        db=db,
        embedding_service=embedding_service,
        employee_id=employee.id,
        org_id=org_id,
        query=(agenda_prompt + "\n" + focus_prompt).strip(),
    )

    knowledge_text = [item.get("text", "") for item in retrieved if item.get("text")]

    context_chunks = build_meeting_context_chunks(meeting, additional_context)
    context_chunks.extend(knowledge_text[:3])

    reasoning_service = get_reasoning_service()
    user_question_lines = [
        "Prepare for the upcoming meeting with advisory language only.",
        "Provide sections titled Talking Points, Questions, and Risks.",
        "Each section should include concise bullet points beginning with phrases like 'Consider...' or 'Watch for...'.",
        "Do not make commitments or definitive statements.",
    ]
    if focus_questions:
        user_question_lines.append("Focus questions to keep in mind:")
        user_question_lines.extend(f"- {question}" for question in focus_questions)

    question = "\n".join(user_question_lines)

    response_text = reasoning_service.generate_response(question, context_chunks)
    structured = _split_structured_output(response_text, MEETING_PREP_HEADINGS)

    for key, values in structured.items():
        if not values:
            structured[key] = [f"Consider reviewing the agenda item: {agenda_prompt[:200]}"]

    sources: List[Dict[str, Any]] = []
    seen_titles: set[str] = set()
    for item in retrieved:
        title = item.get("title") or "Knowledge entry"
        if title in seen_titles:
            continue
        seen_titles.add(title)
        sources.append(
            {
                "title": title,
                "knowledge_type": item.get("knowledge_type", "unknown"),
            }
        )

    return {
        "structured": structured,
        "raw_output": response_text,
        "sources": sources,
    }


def structure_meeting_notes(
    *,
    notes: str,
    reasoning_service: ReasoningService,
) -> Dict[str, List[str]]:
    prompt_lines = [
        "Organize the meeting notes with advisory language only.",
        "Use headings: Discussion Points, Reported Decisions, Open Questions.",
        "Ensure each bullet is phrased as 'It was discussed that...' or 'An action item was mentioned...'.",
    ]
    question = "\n".join(prompt_lines)

    response_text = reasoning_service.generate_response(question, [notes])
    structured = _split_structured_output(response_text, MEETING_NOTES_HEADINGS)

    for key, values in structured.items():
        if not values:
            structured[key] = _fallback_bullets_from_text(notes)
    return structured


def generate_summary_and_actions(
    *,
    meeting: Meeting,
    reasoning_service: ReasoningService,
) -> Dict[str, Any]:
    context_chunks = build_meeting_context_chunks(meeting)
    if not context_chunks:
        raise HTTPException(status_code=400, detail="No notes or agenda available to summarize")

    summary_prompt = (
        "Provide a cautious meeting recap labeled as 'It was discussed that...'. "
        "Avoid commitments or promises."
    )
    summary_text = reasoning_service.generate_response(summary_prompt, context_chunks)

    action_prompt = (
        "List any action items mentioned during the meeting. "
        "Use bullet points starting with 'Suggested action:' and include owner hints in parentheses when available."
    )
    action_text = reasoning_service.generate_response(action_prompt, context_chunks)

    structured = _split_structured_output(summary_text, {"summary": "summary"})
    summary_lines = structured.get("summary") or _fallback_bullets_from_text(summary_text)
    summary_body = "\n".join(f"It was discussed that {line}" if not line.lower().startswith("it was") else line for line in summary_lines)

    actions_structured = _split_structured_output(action_text, {"action items": "action_items"})
    raw_action_items = actions_structured.get("action_items") or _fallback_bullets_from_text(action_text)
    action_items = parse_action_items(raw_action_items)

    return {
        "summary": summary_body,
        "action_items": action_items,
        "raw_summary": summary_text,
        "raw_action_items": action_text,
    }


def update_meeting_notes_record(
    *,
    db: Session,
    meeting: Meeting,
    user_id: UUID,
    additional_notes: str,
    source_label: str,
    metadata: Dict[str, Any],
    mark_as_transcript: bool = False,
) -> Dict[str, List[str]]:
    combined_notes = additional_notes.strip()
    if meeting.raw_notes:
        combined_notes = (meeting.raw_notes + "\n\n" + combined_notes).strip()

    reasoning_service = get_reasoning_service()
    structured = structure_meeting_notes(notes=combined_notes, reasoning_service=reasoning_service)

    meeting.raw_notes = combined_notes
    if mark_as_transcript:
        meeting.transcript = additional_notes

    meeting_metadata = meeting.metadata_store or {}
    history = meeting_metadata.get("notes_history") or []
    history.append(
        {
            "captured_at": datetime.utcnow().isoformat(),
            "source": source_label,
            "length": len(additional_notes),
        }
    )
    meeting_metadata["notes_history"] = history[-20:]
    meeting_metadata["latest_structured_notes"] = structured
    meeting_metadata["last_notes_source"] = source_label
    meeting_metadata["last_notes_metadata"] = metadata
    meeting_metadata["last_notes_updated_by"] = str(user_id)
    meeting.metadata_store = meeting_metadata
    meeting.updated_by_user_id = user_id

    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    return structured


def create_followup_draft(
    *,
    db: Session,
    meeting: Meeting,
    employee: AIEmployee,
    user_id: UUID,
    summary: str,
    action_items: List[Dict[str, Any]],
    request: MeetingSummarizeRequest,
) -> Draft:
    drafting_service = get_drafting_service()

    instructions_lines = [
        "Draft a follow-up email summarizing the meeting. Label it clearly as a draft.",
        "Highlight that nothing has been sent and human review is required before any delivery.",
        "Include a short summary paragraph and bullet action items as suggestions.",
    ]
    instructions_lines.append("Meeting summary:")
    instructions_lines.append(summary)
    if action_items:
        instructions_lines.append("Suggested action items:")
        for item in action_items:
            instructions_lines.append(f"- {item.get('description')}")

    instructions = "\n".join(instructions_lines)
    context = build_meeting_context_chunks(meeting)
    context.append("Summary prepared:\n" + summary)

    draft_output = drafting_service.generate_draft(
        draft_type="email_draft",
        instructions=instructions,
        context=context,
        tone=request.tone,
        audience=request.audience,
    )

    draft = Draft(
        org_id=meeting.org_id,
        employee_id=employee.id,
        draft_type="email_draft",
        title=request.followup_subject or f"Follow-up: {meeting.title}",
        content=draft_output.content,
        status=DRAFT_STATUS,
        trigger="workflow_step",
        metadata_store={
            "source": "meeting_followup",
            "meeting_id": str(meeting.id),
            "explanation": draft_output.explanation,
            "tone_prompt": draft_output.tone_prompt,
        },
        created_by_user_id=user_id,
    )

    db.add(draft)
    db.commit()
    db.refresh(draft)

    link = MeetingDraftLink(meeting_id=meeting.id, draft_id=draft.id)
    db.add(link)
    db.commit()

    return draft


def ensure_employee_active(employee: AIEmployee) -> None:
    if employee.status != "active":
        raise HTTPException(status_code=403, detail="Employee is not active")


def ensure_knowledge_usage_disabled() -> None:
    if not KNOWLEDGE_USAGE_ENABLED:
        raise HTTPException(status_code=403, detail="Knowledge usage is locked until Day 6")

def ensure_tool_execution_enabled() -> None:
    if not TOOL_EXECUTION_ENABLED:
        raise HTTPException(status_code=403, detail="Tool execution is currently disabled")


def ensure_tool_execution_allowed() -> None:
    ensure_tool_execution_enabled()


def get_embedding_service() -> EmbeddingService:
    service = getattr(app.state, "embedding_service", None)
    if service is None:
        service = EmbeddingService()
        app.state.embedding_service = service
    return service


def get_reasoning_service() -> ReasoningService:
    service = getattr(app.state, "reasoning_service", None)
    if service is None:
        service = ReasoningService()
        app.state.reasoning_service = service
    return service


def get_tool_execution_service() -> ToolExecutionService:
    service = getattr(app.state, "tool_execution_service", None)
    if service is None:
        service = ToolExecutionService()
        app.state.tool_execution_service = service
    return service


def get_drafting_service() -> DraftingService:
    service = getattr(app.state, "drafting_service", None)
    if service is None:
        service = DraftingService()
        app.state.drafting_service = service
    return service


def get_speech_service() -> SpeechService:
    service = getattr(app.state, "speech_service", None)
    if service is None:
        service = SpeechService()
        app.state.speech_service = service
    return service


def is_rag_enabled() -> bool:
    return bool(getattr(app.state, "rag_enabled", RAG_ENABLED_DEFAULT))


def set_rag_enabled(enabled: bool) -> None:
    app.state.rag_enabled = bool(enabled)


def ensure_rag_enabled() -> None:
    if not is_rag_enabled():
        raise HTTPException(status_code=503, detail="RAG is currently disabled")


def create_status_note(
    *, db: Session, employee: AIEmployee, org_id: UUID, task: Task, title: str, content: str, kind: str
) -> EmployeeKnowledge:
    note = EmployeeKnowledge(
        employee_id=employee.id,
        org_id=org_id,
        type="status_note",
        title=title,
        raw_content=content,
        metadata_store={
            "task_id": str(task.id),
            "kind": kind,
        },
    )
    db.add(note)
    db.flush()
    return note


def record_safety_event(
    *, db: Session, employee: AIEmployee, org_id: UUID, event_type: str, message: str, metadata: Optional[Dict[str, Any]] = None
) -> SafetyEvent:
    event = SafetyEvent(
        org_id=org_id,
        employee_id=employee.id,
        event_type=event_type,
        message=message,
        metadata_store=metadata or {},
    )
    db.add(event)
    db.flush()
    return event


def ensure_employee_not_blocked(employee: AIEmployee, db: Session, org_id: UUID) -> None:
    if employee.runtime_state == "killed":
        record_safety_event(
            db=db,
            employee=employee,
            org_id=org_id,
            event_type="blocked_killed",
            message="Attempted action while employee is killed",
        )
        raise HTTPException(status_code=403, detail="EMPLOYEE_KILLED")
    if employee.runtime_state == "paused":
        record_safety_event(
            db=db,
            employee=employee,
            org_id=org_id,
            event_type="blocked_paused",
            message="Attempted action while employee is paused",
        )
        raise HTTPException(status_code=403, detail="EMPLOYEE_PAUSED")


def _reset_action_window_if_needed(employee: AIEmployee, now: datetime) -> None:
    if employee.action_window_start is None:
        employee.action_window_start = now
        employee.action_count_window = 0
        return
    elapsed = now - employee.action_window_start
    if elapsed >= timedelta(hours=1):
        employee.action_window_start = now
        employee.action_count_window = 0


def _reset_artifact_day_if_needed(employee: AIEmployee, today: date) -> None:
    if employee.artifact_count_day_date is None or employee.artifact_count_day_date != today:
        employee.artifact_count_day_date = today
        employee.artifact_count_day = 0


def enforce_rate_limits(db: Session, employee: AIEmployee, org_id: UUID) -> None:
    now = datetime.utcnow()
    today = now.date()

    _reset_action_window_if_needed(employee, now)
    _reset_artifact_day_if_needed(employee, today)

    if employee.action_count_window >= employee.max_actions_per_hour:
        record_safety_event(
            db=db,
            employee=employee,
            org_id=org_id,
            event_type="rate_limit_exceeded",
            message="Max actions per hour exceeded",
            metadata={"limit": employee.max_actions_per_hour},
        )
        raise HTTPException(status_code=429, detail="RATE_LIMIT_EXCEEDED")

    if employee.artifact_count_day >= employee.max_artifacts_per_day:
        record_safety_event(
            db=db,
            employee=employee,
            org_id=org_id,
            event_type="rate_limit_exceeded",
            message="Max artifacts per day exceeded",
            metadata={"limit": employee.max_artifacts_per_day},
        )
        raise HTTPException(status_code=429, detail="RATE_LIMIT_EXCEEDED")


def register_action(db: Session, employee: AIEmployee, *, artifact_created: bool) -> None:
    now = datetime.utcnow()
    today = now.date()
    _reset_action_window_if_needed(employee, now)
    _reset_artifact_day_if_needed(employee, today)

    employee.action_count_window += 1
    if artifact_created:
        employee.artifact_count_day += 1
    employee.last_action_at = now
    db.add(employee)


def update_task_status(task: Task, status: str) -> None:
    task.status = status
    task.updated_at = datetime.utcnow()


def set_wait_state(
    *,
    task: Task,
    employee: AIEmployee,
    wait_reason: str,
    wait_condition: str,
) -> None:
    update_task_status(task, "waiting")
    task.wait_reason = wait_reason
    task.wait_condition = wait_condition
    task.blocked_at = datetime.utcnow()
    employee.runtime_state = "waiting"
    employee.current_focus = task.title


def clear_wait_state(
    *,
    task: Task,
    employee: AIEmployee,
) -> None:
    task.wait_reason = None
    task.wait_condition = None
    task.blocked_at = None
    update_task_status(task, "working")
    employee.runtime_state = "idle"
    employee.current_focus = task.title


def load_employee(employee_id: UUID, org_id: UUID, db: Session) -> AIEmployee:
    request_auth = get_request_auth_context()
    if request_auth:
        employee = require_employee_access(db, request_auth, employee_id)
        if employee.org_id != org_id:
            raise HTTPException(status_code=404, detail="Employee not found")
        return employee

    employee = (
        db.query(AIEmployee)
        .filter(
            AIEmployee.id == employee_id,
            AIEmployee.org_id == org_id,
        )
        .first()
    )

    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    return employee


def load_task_for_org(task_id: UUID, org_id: UUID, db: Session) -> Task:
    request_auth = get_request_auth_context()
    if request_auth:
        task = require_task_access(db, request_auth, task_id)
        owner = db.query(AIEmployee).filter(AIEmployee.id == task.employee_id).first()
        if not owner or owner.org_id != org_id:
            raise HTTPException(status_code=404, detail="Task not found")
        return task

    task = (
        db.query(Task)
        .join(AIEmployee, Task.employee_id == AIEmployee.id)
        .filter(Task.id == task_id, AIEmployee.org_id == org_id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


def _has_external_effect(task: Task, workflow: Optional[Workflow]) -> bool:
    desc = (task.description or "").lower()
    external_keywords = ["email", "send", "publish", "share", "post", "notify", "message"]
    if any(word in desc for word in external_keywords):
        return True
    if workflow and workflow.steps:
        for step in workflow.steps:
            if step.get("step_type") == "TOOL":
                return True
    return False


def _is_missing_info(task: Task, workflow: Optional[Workflow]) -> bool:
    desc = (task.description or "").strip()
    desc_lower = desc.lower()
    if len(desc) < 20:
        return True
    missing_tokens = ["tbd", "missing", "unknown", "need info", "todo", "?", "later"]
    if any(token in desc_lower for token in missing_tokens):
        return True
    if workflow and (not workflow.steps or len(workflow.steps) == 0):
        return True
    return False


def _determine_decision(task: Task, workflow: Optional[Workflow]) -> Dict[str, str]:
    if _is_missing_info(task, workflow):
        return {
            "decision_type": "ask_question",
            "reason": "Missing required context to proceed; gather more information first.",
            "confidence": "medium",
        }

    if _has_external_effect(task, workflow):
        return {
            "decision_type": "request_approval",
            "reason": "Action may have external effects; human approval required before proceeding.",
            "confidence": "high",
        }

    if task.priority == "low":
        return {
            "decision_type": "wait",
            "reason": "Task is low priority; defer action until higher-priority work is addressed.",
            "confidence": "medium",
        }

    if workflow:
        return {
            "decision_type": "run_workflow",
            "reason": "Task has sufficient context and linked workflow; safe to run once.",
            "confidence": "high",
        }

    return {
        "decision_type": "ask_question",
        "reason": "No linked workflow available; request guidance before acting.",
        "confidence": "medium",
    }


def load_tool(tool_id: UUID, db: Session) -> ToolDefinition:
    tool = db.query(ToolDefinition).filter(ToolDefinition.id == tool_id).first()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    return tool


def load_tool_operation(operation_id: UUID, db: Session) -> ToolOperation:
    operation = db.query(ToolOperation).filter(ToolOperation.id == operation_id).first()
    if not operation:
        raise HTTPException(status_code=404, detail="Tool operation not found")
    return operation


def load_draft(draft_id: UUID, org_id: UUID, db: Session) -> Draft:
    request_auth = get_request_auth_context()
    if request_auth:
        return require_draft_access(db, request_auth, draft_id)

    draft = (
        db.query(Draft)
        .filter(
            Draft.id == draft_id,
            Draft.org_id == org_id,
        )
        .first()
    )
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")

    return draft


def load_trigger(trigger_id: UUID, org_id: UUID, db: Session) -> Trigger:
    request_auth = get_request_auth_context()
    if request_auth:
        return require_trigger_access(db, request_auth, trigger_id)

    trigger = (
        db.query(Trigger)
        .filter(
            Trigger.id == trigger_id,
            Trigger.org_id == org_id,
        )
        .first()
    )
    if not trigger:
        raise HTTPException(status_code=404, detail="Trigger not found")
    return trigger


def load_meeting(meeting_id: UUID, org_id: UUID, db: Session) -> Meeting:
    request_auth = get_request_auth_context()
    if request_auth:
        return require_meeting_access(db, request_auth, meeting_id)

    meeting = (
        db.query(Meeting)
        .filter(
            Meeting.id == meeting_id,
            Meeting.org_id == org_id,
        )
        .first()
    )
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return meeting


def load_tool_approval_request(approval_id: UUID, org_id: UUID, db: Session) -> ToolApprovalRequest:
    request_auth = get_request_auth_context()
    if request_auth:
        return require_approval_access(db, request_auth, approval_id)

    approval = (
        db.query(ToolApprovalRequest)
        .filter(
            ToolApprovalRequest.id == approval_id,
            ToolApprovalRequest.org_id == org_id,
        )
        .first()
    )
    if not approval:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return approval


def ensure_employee_not_killed(employee: AIEmployee) -> None:
    if employee.killed:
        raise HTTPException(status_code=423, detail="Employee is killed; execution blocked")


def _reset_action_window(employee: AIEmployee) -> None:
    employee.action_window_start = datetime.utcnow()
    employee.action_count_window = 0


def check_rate_limit(employee: AIEmployee, db: Session, org_id: UUID) -> None:
    now = datetime.utcnow()
    if not employee.action_window_start or (now - employee.action_window_start) > timedelta(hours=1):
        _reset_action_window(employee)
    if employee.action_count_window >= employee.max_actions_per_hour:
        event = SafetyEvent(
            org_id=org_id,
            employee_id=employee.id,
            event_type="rate_limit_exceeded",
            message="Rate limit exceeded for employee",
        )
        db.add(event)
        db.commit()
        raise HTTPException(status_code=429, detail="Rate limit exceeded for employee")


def record_task_log(db: Session, task: Task, event: str, payload: Optional[Dict[str, Any]] = None) -> TaskLog:
    log = TaskLog(task_id=task.id, event=event, payload=payload or {})
    db.add(log)
    db.flush()
    return log


def record_artifact(
    db: Session,
    *,
    task: Task,
    employee: AIEmployee,
    org_id: UUID,
    artifact_type: str,
    content: str = "",
    metadata: Optional[Dict[str, Any]] = None,
) -> TaskArtifact:
    artifact = TaskArtifact(
        task_id=task.id,
        employee_id=employee.id,
        org_id=org_id,
        artifact_type=artifact_type,
        content=content,
        metadata_store=metadata or {},
    )
    db.add(artifact)
    db.flush()
    return artifact


async def stale_task_monitor() -> None:
    while True:
        try:
            await asyncio.sleep(STALE_MONITOR_INTERVAL_SECONDS)
            await check_stale_tasks()
        except Exception:
            logger.exception("Stale task monitor error")


async def check_stale_tasks() -> None:
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        working_threshold = now - timedelta(minutes=STALE_WORKING_MINUTES)
        approval_threshold = now - timedelta(hours=STALE_APPROVAL_HOURS)

        with db.begin():
            stale_working = (
                db.query(Task)
                    .filter(Task.status == "working", Task.updated_at < working_threshold)
                    .with_for_update()
                    .all()
            )
            stale_approvals = (
                db.query(Task)
                    .filter(Task.status == "approval_required", Task.updated_at < approval_threshold)
                    .with_for_update()
                    .all()
            )

            for stale_task in stale_working:
                _mark_task_stale(db, stale_task, "working_timeout", STALE_WORKING_MINUTES)
            for stale_task in stale_approvals:
                _mark_task_stale(db, stale_task, "approval_timeout", STALE_APPROVAL_HOURS * 60)
    finally:
        db.close()


def _mark_task_stale(db: Session, task: Task, reason: str, threshold_minutes: int) -> None:
    employee = db.query(AIEmployee).filter(AIEmployee.id == task.employee_id).one_or_none()
    if not employee:
        return

    employee.runtime_state = "idle"
    employee.health_failures += 1
    task.status = "failed"
    task.wait_reason = None
    task.updated_at = datetime.utcnow()

    metadata = {
        "failure_category": "stale_task",
        "stale_reason": reason,
        "threshold_minutes": threshold_minutes,
        "executor_stage": "stale_monitor",
    }

    record_artifact(
        db,
        task=task,
        employee=employee,
        org_id=employee.org_id,
        artifact_type="failure",
        content="Task automatically failed due to staleness.",
        metadata=metadata,
    )
    record_task_log(db, task, "stale_task_failed", metadata)
    db.add(task)
    db.add(employee)


class PlanGateError(Exception):
    def __init__(self, reason: str, enforced_status: str) -> None:
        self.reason = reason
        self.enforced_status = enforced_status
        super().__init__(reason)


def get_health_summary(employee: AIEmployee) -> Dict[str, Any]:
    return {
        "actions_count": employee.health_actions,
        "waits_count": employee.health_waits,
        "failures_count": employee.health_failures,
        "last_action_at": employee.last_action_at.isoformat() if employee.last_action_at else None,
        "killed": bool(employee.killed),
    }


def create_approval(db: Session, task: Task) -> Approval:
    approval = Approval(task_id=task.id, status="pending")
    db.add(approval)
    db.flush()
    return approval


def run_action_executor(task: Task, employee: AIEmployee, org_id: UUID, db: Session) -> Dict[str, Any]:
    plan: Optional[Plan] = None
    try:
        db.refresh(task)
        current_status = task.status
        if current_status in {"completed", "failed"}:
            raise HTTPException(status_code=409, detail="Task already finalized")
        if current_status == "working":
            raise HTTPException(status_code=409, detail="Task already in progress")

        ensure_employee_not_killed(employee)
        check_rate_limit(employee, db, org_id)

        plan = ensure_plan_state(db=db, task=task, employee=employee)
        policy = ensure_autonomy_policy_record(db, employee.id)
        allowed, reason, enforced_status = plan_allows_execution(plan=plan, policy=policy)
        if not allowed:
            bypass_flag = os.environ.get("EXECUTOR_TEST_MODE", "").strip().lower()
            if bypass_flag not in {"1", "true", "yes"}:
                raise PlanGateError(reason, enforced_status)
            logger.warning(
                "Bypassing plan gate for executor test mode",
                extra={"task_id": str(task.id), "plan_id": str(plan.id) if plan and plan.id else None},
            )

        if db.in_transaction():
            db.rollback()

        permitted_statuses = {"planning", "waiting", "approval_required"}

        with db.begin():
            task = (
                db.query(Task)
                .filter(Task.id == task.id)
                .with_for_update()
                .one()
            )

            if task.status not in permitted_statuses:
                raise HTTPException(status_code=409, detail="Invalid task state for execution")

            stamp_plan_lifecycle(plan, "execution_started_at")
            plan.status = "executing"
            db.add(plan)

            crash_flag = os.environ.get("FORCE_EXECUTOR_CRASH", "").strip().lower()
            if crash_flag in {"1", "true", "yes"}:
                raise RuntimeError("S5 failure boundary test")

            now = datetime.utcnow()
            employee.last_action_at = now
            employee.health_actions += 1
            employee.action_count_window += 1

            result: Dict[str, Any] = {
                "task_id": str(task.id),
                "plan_id": str(plan.id),
                "plan_status": plan.status,
            }

            if task.task_type == "missing_info":
                update_task_status(task, "waiting")
                task.wait_reason = "missing_info"
                employee.runtime_state = "waiting"
                employee.health_waits += 1
                record_artifact(
                    db,
                    task=task,
                    employee=employee,
                    org_id=org_id,
                    artifact_type="question",
                    content="Please provide the missing information to proceed.",
                )
                record_task_log(db, task, "waiting_missing_info", {"reason": "missing_info"})
                result.update({"status": task.status})
            elif task.task_type == "approval_needed":
                update_task_status(task, "approval_required")
                employee.runtime_state = "waiting"
                approval = create_approval(db, task)
                record_artifact(
                    db,
                    task=task,
                    employee=employee,
                    org_id=org_id,
                    artifact_type="approval_request",
                    content="Approval required before proceeding.",
                    metadata={"approval_id": str(approval.id)},
                )
                record_task_log(db, task, "approval_required", {"approval_id": str(approval.id)})
                result.update({"status": task.status, "approval_id": str(approval.id)})
            elif task.task_type == "tool_failure":
                update_task_status(task, "failed")
                employee.runtime_state = "idle"
                employee.health_failures += 1
                record_artifact(
                    db,
                    task=task,
                    employee=employee,
                    org_id=org_id,
                    artifact_type="failure",
                    content="Dummy tool failed as expected.",
                    metadata={"failure_category": "tool_failure"},
                )
                record_task_log(db, task, "tool_failed", {"detail": "always_fail tool"})
                result.update({"status": task.status})
            elif task.task_type == "general":
                query_text = (task.description or task.title or "").strip()
                embedding_service = get_embedding_service()
                ensure_employee_knowledge_indexed(db, embedding_service, employee)
                retrieved = retrieve_knowledge(
                    db=db,
                    embedding_service=embedding_service,
                    employee_id=employee.id,
                    org_id=org_id,
                    query=query_text,
                    limit=5,
                )
                references = build_reference_entries(retrieved or [], limit=5)
                employee_instructions = ""
                if isinstance(employee.permissions, dict):
                    employee_instructions = (employee.permissions.get("instructions") or "").strip()

                reasoning_service = get_reasoning_service()
                answer = reasoning_service.generate_employee_response(
                    employee_name=employee.name or "AI Employee",
                    role=employee.role,
                    instructions=employee_instructions,
                    command=query_text or "Complete this task",
                    retrieved_context=retrieved or [],
                )

                update_task_status(task, "completed")
                employee.runtime_state = "idle"
                record_artifact(
                    db,
                    task=task,
                    employee=employee,
                    org_id=org_id,
                    artifact_type="completion",
                    content=answer,
                    metadata={
                        "sources": references,
                        "query": query_text,
                    },
                )
                record_task_log(
                    db,
                    task,
                    "completed",
                    {
                        "query": query_text,
                        "sources_count": len(references),
                    },
                )
                result.update(
                    {
                        "status": task.status,
                        "answer": answer,
                        "sources": references,
                    }
                )
            else:
                raise ValueError(f"Unsupported task type: {task.task_type}")

            plan.status = "completed"
            stamp_plan_lifecycle(plan, "execution_completed_at")
            result["plan_status"] = plan.status

            db.add(task)
            db.add(employee)
            db.add(plan)

        db.refresh(task)
        db.refresh(employee)
        if plan is not None:
            db.refresh(plan)
        return result
    except PlanGateError as gate_exc:
        if db.in_transaction():
            db.rollback()
        return handle_plan_gate_failure(
            db=db,
            task=task,
            employee=employee,
            plan=plan,
            org_id=org_id,
            reason=gate_exc.reason,
            enforced_status=gate_exc.enforced_status,
        )
    except HTTPException:
        if db.in_transaction():
            db.rollback()
        raise
    except Exception as exc:
        if db.in_transaction():
            db.rollback()
        logger.exception("run_action_executor failure", extra={"task_id": str(task.id)})
        failure_metadata = {
            "error_type": exc.__class__.__name__,
            "error_message": str(exc),
            "stack_trace": traceback.format_exc(),
        }
        with db.begin():
            update_task_status(task, "failed")
            employee.runtime_state = "idle"
            employee.health_failures += 1
            record_artifact(
                db,
                task=task,
                employee=employee,
                org_id=org_id,
                artifact_type="failure",
                content="Executor encountered an unexpected error.",
                metadata=failure_metadata,
            )
            record_task_log(db, task, "executor_failed", failure_metadata)
            db.add(task)
            db.add(employee)
            if plan is not None:
                db.add(plan)
        raise HTTPException(status_code=500, detail="Executor failure") from exc
def ensure_voice_intent_allowed(metadata: Dict[str, Any]) -> None:
    intent = str(metadata.get("intent", "")).strip().lower()
    if intent and intent in VOICE_BLOCKED_INTENTS:
        raise HTTPException(status_code=400, detail="Voice input cannot be used for approvals or final decisions")


def log_voice_interaction(
    *,
    db: Session,
    org_id: UUID,
    employee_id: UUID,
    initiated_by_user_id: UUID,
    interaction_type: str,
    metadata: Optional[Dict[str, Any]] = None,
    input_transcript: Optional[str] = None,
    output_transcript: Optional[str] = None,
    output_audio: Optional[SpeechSynthesisResult] = None,
    task_id: Optional[UUID] = None,
    workflow_run_id: Optional[UUID] = None,
    session_id: Optional[str] = None,
    status: str = "completed",
) -> VoiceInteractionLog:
    audio_mime = None
    audio_data_uri = None
    if output_audio:
        audio_mime = output_audio.mime_type
        payload = output_audio.audio_b64
        if payload:
            audio_data_uri = payload if payload.startswith("data:") else f"data:{audio_mime};base64,{payload}"

    resolved_session_id = None
    if session_id:
        resolved_session_id = parse_optional_uuid(session_id)
        if resolved_session_id is None:
            raise HTTPException(status_code=400, detail="session_id must be a valid UUID")

    record_kwargs = {
        "org_id": org_id,
        "employee_id": employee_id,
        "initiated_by_user_id": initiated_by_user_id,
        "interaction_type": interaction_type,
        "task_id": task_id,
        "workflow_run_id": workflow_run_id,
        "input_transcript": input_transcript,
        "output_transcript": output_transcript,
        "output_audio_mime_type": audio_mime,
        "output_audio_data_uri": audio_data_uri,
        "status": status,
        "metadata_store": metadata or {},
    }
    if resolved_session_id:
        record_kwargs["session_id"] = resolved_session_id

    log_record = VoiceInteractionLog(**record_kwargs)

    db.add(log_record)
    db.commit()
    db.refresh(log_record)
    return log_record


def ensure_admin_user(auth: Dict[str, Any], db: Session) -> User:
    user_identifier = auth.get("user_id")
    if not user_identifier:
        raise HTTPException(status_code=401, detail="Missing user context")

    try:
        user_id = UUID(str(user_identifier))
    except Exception as exc:  # pragma: no cover - invalid token payload
        raise HTTPException(status_code=401, detail="Invalid user context") from exc

    user = (
        db.query(User)
        .filter(User.id == user_id)
        .first()
    )
    if not user or user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return user


def normalize_workflow_status(value: str) -> str:
    normalized = value.strip().lower()
    mapping = {
        "enabled": WORKFLOW_STATUS_ENABLED,
        "disabled": WORKFLOW_STATUS_DISABLED,
    }
    if normalized not in mapping:
        raise HTTPException(status_code=400, detail="Workflow status must be enabled or disabled")
    return mapping[normalized]


def ensure_valid_workflow_steps(
    *,
    steps: List[WorkflowStepDefinition],
    employee: AIEmployee,
    db: Session,
) -> List[Dict[str, Any]]:
    if not steps:
        raise HTTPException(status_code=400, detail="Workflow must include at least one step")

    normalized_steps: List[Dict[str, Any]] = []
    stop_encountered = False

    for index, step in enumerate(steps):
        data: Dict[str, Any] = {
            "step_type": step.step_type,
            "title": step.title.strip() if step.title else None,
            "context_notes": [note for note in step.context_notes if note],
        }

        if step.step_type == "THINK":
            instructions = (step.instructions or "").strip()
            if not instructions:
                raise HTTPException(status_code=400, detail=f"Step {index + 1} (THINK) requires instructions")
            data.update({"instructions": instructions})

        elif step.step_type == "ASK":
            prompt = (step.ask_prompt or "").strip()
            if not prompt:
                raise HTTPException(status_code=400, detail=f"Step {index + 1} (ASK) requires an ask_prompt")
            data.update({"ask_prompt": prompt})

        elif step.step_type == "TOOL":
            if not step.tool_id or not step.tool_operation:
                raise HTTPException(status_code=400, detail=f"Step {index + 1} (TOOL) requires tool_id and tool_operation")

            tool = load_tool(step.tool_id, db)
            _, assigned_tool_ids = get_employee_tool_details(db, employee.id, employee.org_id)
            if str(tool.id) not in assigned_tool_ids:
                raise HTTPException(status_code=400, detail=f"Tool in step {index + 1} is not assigned to the employee")

            parameters = step.tool_parameters or {}
            data.update(
                {
                    "tool_id": str(tool.id),
                    "tool_operation": step.tool_operation.strip(),
                    "tool_parameters": parameters,
                    "tool_name": tool.name,
                }
            )

            if step.instructions:
                data["instructions"] = step.instructions.strip()

        elif step.step_type == "DRAFT":
            draft_type = (step.draft_type or "").strip()
            if draft_type not in ALLOWED_DRAFT_TYPES:
                raise HTTPException(status_code=400, detail=f"Step {index + 1} (DRAFT) must use a supported draft type")

            instructions = (step.instructions or "").strip()
            if not instructions:
                raise HTTPException(status_code=400, detail=f"Step {index + 1} (DRAFT) requires instructions")

            data.update(
                {
                    "draft_type": draft_type,
                    "instructions": instructions,
                    "draft_title": (step.draft_title or "").strip() or None,
                    "tone": (step.tone or "").strip() or None,
                    "audience": (step.audience or "").strip() or None,
                }
            )

        elif step.step_type == "STOP":
            stop_encountered = True
            data.update({})

        normalized_steps.append(data)

    if not stop_encountered or normalized_steps[-1]["step_type"] != "STOP":
        raise HTTPException(status_code=400, detail="Workflows must end with a STOP step")

    return normalized_steps


def serialize_workflow(workflow: Workflow) -> Dict[str, Any]:
    return {
        "id": str(workflow.id),
        "org_id": str(workflow.org_id),
        "employee_id": str(workflow.employee_id),
        "name": workflow.name,
        "description": workflow.description,
        "steps": workflow.steps or [],
        "status": workflow.status,
        "created_at": workflow.created_at.isoformat() if workflow.created_at else None,
        "updated_at": workflow.updated_at.isoformat() if workflow.updated_at else None,
    }


def serialize_workflow_run(run: WorkflowRun) -> Dict[str, Any]:
    return {
        "id": str(run.id),
        "workflow_id": str(run.workflow_id),
        "org_id": str(run.org_id),
        "employee_id": str(run.employee_id),
        "status": run.status,
        "current_step_index": run.current_step_index,
        "waiting_reason": run.waiting_reason,
        "pending_approval_id": str(run.pending_approval_id) if run.pending_approval_id else None,
        "active_log_id": str(run.active_log_id) if run.active_log_id else None,
        "last_error": run.last_error,
        "run_label": run.run_label,
        "metadata": run.metadata_store or {},
        "created_by_user_id": str(run.created_by_user_id) if run.created_by_user_id else None,
        "resumed_by_user_id": str(run.resumed_by_user_id) if run.resumed_by_user_id else None,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "updated_at": run.updated_at.isoformat() if run.updated_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }


def serialize_workflow_log(log_entry: WorkflowRunLog) -> Dict[str, Any]:
    return {
        "id": str(log_entry.id),
        "workflow_run_id": str(log_entry.workflow_run_id),
        "workflow_id": str(log_entry.workflow_id),
        "step_index": log_entry.step_index,
        "step_type": log_entry.step_type,
        "status": log_entry.status,
        "input_payload": log_entry.input_payload or {},
        "output_payload": log_entry.output_payload or {},
        "approval_request_id": str(log_entry.approval_request_id) if log_entry.approval_request_id else None,
        "draft_id": str(log_entry.draft_id) if log_entry.draft_id else None,
        "tool_execution_id": str(log_entry.tool_execution_id) if log_entry.tool_execution_id else None,
        "created_at": log_entry.created_at.isoformat() if log_entry.created_at else None,
        "updated_at": log_entry.updated_at.isoformat() if log_entry.updated_at else None,
    }


def load_workflow(workflow_id: UUID, org_id: UUID, db: Session) -> Workflow:
    request_auth = get_request_auth_context()
    if request_auth:
        return require_workflow_access(db, request_auth, workflow_id)

    workflow = (
        db.query(Workflow)
        .filter(Workflow.id == workflow_id, Workflow.org_id == org_id)
        .first()
    )
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    return workflow


def load_workflow_run(run_id: UUID, org_id: UUID, db: Session) -> WorkflowRun:
    request_auth = get_request_auth_context()
    if request_auth:
        return require_workflow_run_access(db, request_auth, run_id)

    run = (
        db.query(WorkflowRun)
        .filter(WorkflowRun.id == run_id, WorkflowRun.org_id == org_id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Workflow run not found")

    return run


def _build_step_input_snapshot(step_data: Dict[str, Any]) -> Dict[str, Any]:
    snapshot: Dict[str, Any] = {
        "title": step_data.get("title"),
        "context_notes": step_data.get("context_notes", []),
    }
    step_type = step_data.get("step_type")
    if step_type in {"THINK", "DRAFT"}:
        snapshot["instructions"] = step_data.get("instructions")
    if step_type == "ASK":
        snapshot["ask_prompt"] = step_data.get("ask_prompt")
    if step_type == "TOOL":
        snapshot.update(
            {
                "tool_id": step_data.get("tool_id"),
                "tool_operation": step_data.get("tool_operation"),
                "tool_parameters": step_data.get("tool_parameters", {}),
                "tool_name": step_data.get("tool_name"),
                "instructions": step_data.get("instructions"),
            }
        )
    if step_type == "DRAFT":
        snapshot.update(
            {
                "draft_type": step_data.get("draft_type"),
                "draft_title": step_data.get("draft_title"),
                "tone": step_data.get("tone"),
                "audience": step_data.get("audience"),
            }
        )
    return snapshot


def _process_think_step(
    *,
    db: Session,
    employee: AIEmployee,
    org_id: UUID,
    step_data: Dict[str, Any],
    log_entry: WorkflowRunLog,
) -> None:
    instructions = step_data.get("instructions", "").strip()
    context_notes = step_data.get("context_notes", [])

    embedding_service = get_embedding_service()
    ensure_employee_knowledge_indexed(db, embedding_service, employee)

    retrieved = retrieve_knowledge(
        db=db,
        embedding_service=embedding_service,
        employee_id=employee.id,
        org_id=org_id,
        query=instructions or employee.role,
    )

    knowledge_chunks = [item.get("text", "") for item in retrieved if item.get("text")]
    reasoning_context = knowledge_chunks or context_notes or [instructions]

    reasoning_service = get_reasoning_service()
    response = reasoning_service.generate_response(instructions or employee.role, reasoning_context)
    response = response.strip() or "I need more information or confirmation before proceeding."

    sources: List[Dict[str, str]] = []
    seen_titles: set[str] = set()
    for item in retrieved:
        title = item.get("title") or "Unknown source"
        if title in seen_titles:
            continue
        seen_titles.add(title)
        sources.append(
            {
                "title": title,
                "knowledge_type": item.get("knowledge_type", "unknown"),
            }
        )

    log_entry.output_payload = {
        "analysis": response,
        "sources": sources,
        "context_notes": context_notes,
    }
    log_entry.status = LOG_STATUS_COMPLETED


def _process_ask_step(
    *,
    run: WorkflowRun,
    log_entry: WorkflowRunLog,
    step_data: Dict[str, Any],
) -> None:
    prompt = step_data.get("ask_prompt", "")
    log_entry.status = LOG_STATUS_WAITING
    log_entry.output_payload = {
        "state": "waiting",
        "prompt": prompt,
    }
    run.status = RUN_STATUS_PAUSED
    run.waiting_reason = "awaiting_human_response"
    run.active_log_id = log_entry.id


def _process_tool_step(
    *,
    db: Session,
    run: WorkflowRun,
    workflow: Workflow,
    employee: AIEmployee,
    org_id: UUID,
    step_data: Dict[str, Any],
    log_entry: WorkflowRunLog,
) -> str:
    ensure_tool_execution_allowed()

    tool_id = UUID(step_data["tool_id"])
    tool = load_tool(tool_id, db)
    operation = (step_data.get("tool_operation") or "").strip()
    parameters = step_data.get("tool_parameters", {})
    justification = (step_data.get("instructions") or "").strip()

    execution_service = get_tool_execution_service()
    risk_level = normalize_risk_level(tool.risk_level)

    if risk_level == "high":
        summary = "Execution blocked: high-risk tools cannot run in Day 11 workflows."
        log_entry.status = LOG_STATUS_ABORTED
        log_entry.output_payload = {
            "summary": summary,
            "risk_level": risk_level,
        }
        run.status = RUN_STATUS_STOPPED
        run.waiting_reason = None
        run.active_log_id = None
        run.last_error = summary
        run.completed_at = datetime.utcnow()
        return "stopped"

    _, assigned_tool_ids = get_employee_tool_details(db, employee.id, org_id)
    if str(tool.id) not in assigned_tool_ids:
        raise HTTPException(status_code=400, detail="Tool is not assigned to the employee")

    if risk_level == "medium" or tool.approval_required:
        if not justification:
            justification = f"{tool.name} requires approval before running {operation}."

        approval_request = ToolApprovalRequest(
            employee_id=employee.id,
            org_id=org_id,
            tool_id=tool.id,
            tool_name=tool.name,
            operation=operation,
            action_description=justification,
            risk_level="medium",
            parameters=parameters,
            status="pending",
            requested_at=datetime.utcnow(),
        )
        db.add(approval_request)
        db.flush()

        tool_log = record_tool_execution(
            db,
            employee=employee,
            tool=tool,
            operation=operation,
            status="pending_approval",
            parameters=parameters,
            summary="Awaiting human approval before execution.",
            result_payload={
                "workflow_id": str(workflow.id),
                "workflow_run_id": str(run.id),
                "step_index": log_entry.step_index,
            },
            approval_request=approval_request,
        )

        run.status = RUN_STATUS_PAUSED
        run.waiting_reason = "awaiting_tool_approval"
        run.pending_approval_id = approval_request.id
        run.active_log_id = log_entry.id

        log_entry.status = LOG_STATUS_WAITING
        log_entry.approval_request_id = approval_request.id
        log_entry.tool_execution_id = tool_log.id
        log_entry.output_payload = {
            "state": "waiting_approval",
            "approval_request_id": str(approval_request.id),
            "tool_log_id": str(tool_log.id),
        }
        return "paused"

    try:
        result_payload, execution_summary = execution_service.execute(
            tool=tool,
            operation=operation,
            parameters=parameters,
            db=db,
            employee=employee,
        )
    except ToolExecutionError as exc:
        message = f"Tool execution failed: {exc}"
        log_entry.status = LOG_STATUS_ABORTED
        log_entry.output_payload = {
            "error": message,
        }
        run.status = RUN_STATUS_PAUSED
        run.last_error = message
        run.active_log_id = log_entry.id
        run.waiting_reason = "tool_execution_error"
        return "paused_with_error"

    tool_log = record_tool_execution(
        db,
        employee=employee,
        tool=tool,
        operation=operation,
        status="completed",
        parameters=parameters,
        summary=execution_summary,
        result_payload=result_payload,
    )

    log_entry.status = LOG_STATUS_COMPLETED
    log_entry.tool_execution_id = tool_log.id
    log_entry.output_payload = {
        "summary": execution_summary,
        "result": result_payload,
        "risk_level": risk_level,
    }
    return "continue"


def _process_draft_step(
    *,
    db: Session,
    employee: AIEmployee,
    org_id: UUID,
    step_data: Dict[str, Any],
    log_entry: WorkflowRunLog,
    run: WorkflowRun,
) -> None:
    instructions = step_data.get("instructions", "").strip()
    if not instructions:
        raise HTTPException(status_code=400, detail="Draft step requires instructions")

    embedding_service = get_embedding_service()
    ensure_employee_knowledge_indexed(db, embedding_service, employee)

    retrieved = retrieve_knowledge(
        db=db,
        embedding_service=embedding_service,
        employee_id=employee.id,
        org_id=org_id,
        query=instructions,
    )

    retrieved_texts = [item.get("text", "") for item in retrieved if item.get("text")]
    retrieved_sources = []
    for entry in retrieved:
        title = entry.get("title") or "Unnamed source"
        knowledge_type = entry.get("knowledge_type") or "unknown"
        retrieved_sources.append(f"{title} ({knowledge_type})")

    manual_context = [note for note in step_data.get("context_notes", []) if note]
    combined_context = retrieved_texts + manual_context

    drafting_service = get_drafting_service()
    draft_output = drafting_service.generate_draft(
        draft_type=step_data.get("draft_type"),
        instructions=instructions,
        context=combined_context,
        tone=step_data.get("tone"),
        audience=step_data.get("audience"),
    )

    metadata_store: Dict[str, Any] = {
        "explanation": draft_output.explanation,
        "tone_prompt": draft_output.tone_prompt,
        "context_sources": draft_output.context_sources,
        "retrieved_sources": retrieved_sources,
        "manual_context": manual_context,
        "workflow_id": str(run.workflow_id),
        "workflow_run_id": str(run.id),
        "step_index": log_entry.step_index,
        "instructions": instructions,
    }

    draft = Draft(
        org_id=employee.org_id,
        employee_id=employee.id,
        draft_type=step_data.get("draft_type"),
        title=step_data.get("draft_title"),
        content=draft_output.content,
        status=DRAFT_STATUS,
        trigger="workflow_step",
        metadata_store=metadata_store,
        created_by_user_id=run.created_by_user_id,
        requested_feedback=draft_output.tone_prompt,
    )
    db.add(draft)
    db.flush()

    log_entry.status = LOG_STATUS_COMPLETED
    log_entry.draft_id = draft.id
    log_entry.output_payload = {
        "draft_id": str(draft.id),
        "draft_type": draft.draft_type,
        "title": draft.title,
        "explanation": draft_output.explanation,
        "tone_prompt": draft_output.tone_prompt,
    }


def _process_stop_step(
    *,
    run: WorkflowRun,
    log_entry: WorkflowRunLog,
) -> None:
    log_entry.status = LOG_STATUS_COMPLETED
    log_entry.output_payload = {
        "message": "Workflow stopped by design.",
    }
    run.status = RUN_STATUS_COMPLETED
    run.waiting_reason = None
    run.active_log_id = None
    run.completed_at = datetime.utcnow()


def advance_workflow_run(
    *,
    db: Session,
    run: WorkflowRun,
    workflow: Workflow,
    employee: AIEmployee,
    org_id: UUID,
) -> None:
    steps = workflow.steps or []
    total_steps = len(steps)
    if total_steps == 0:
        run.status = RUN_STATUS_COMPLETED
        run.completed_at = datetime.utcnow()
        db.add(run)
        db.commit()
        return

    while run.current_step_index < total_steps:
        step_index = run.current_step_index
        step_data = steps[step_index]
        step_type = step_data.get("step_type")

        log_entry = WorkflowRunLog(
            workflow_run_id=run.id,
            workflow_id=workflow.id,
            step_index=step_index,
            step_type=step_type,
            status=LOG_STATUS_PENDING,
            input_payload={
                "step": _build_step_input_snapshot(step_data),
                "run_metadata": run.metadata_store or {},
            },
        )
        db.add(log_entry)
        db.flush()

        run.active_log_id = log_entry.id
        run.status = RUN_STATUS_RUNNING
        run.waiting_reason = None

        try:
            if step_type == "THINK":
                _process_think_step(
                    db=db,
                    employee=employee,
                    org_id=org_id,
                    step_data=step_data,
                    log_entry=log_entry,
                )
                run.current_step_index += 1
                run.active_log_id = None

            elif step_type == "ASK":
                _process_ask_step(run=run, log_entry=log_entry, step_data=step_data)
                db.commit()
                return

            elif step_type == "TOOL":
                outcome = _process_tool_step(
                    db=db,
                    run=run,
                    workflow=workflow,
                    employee=employee,
                    org_id=org_id,
                    step_data=step_data,
                    log_entry=log_entry,
                )
                if outcome == "paused":
                    db.commit()
                    return
                if outcome == "paused_with_error":
                    db.commit()
                    return
                if outcome == "stopped":
                    run.current_step_index = total_steps
                    db.commit()
                    return
                run.current_step_index += 1
                run.active_log_id = None

            elif step_type == "DRAFT":
                _process_draft_step(
                    db=db,
                    employee=employee,
                    org_id=org_id,
                    step_data=step_data,
                    log_entry=log_entry,
                    run=run,
                )
                run.current_step_index += 1
                run.active_log_id = None

            elif step_type == "STOP":
                _process_stop_step(run=run, log_entry=log_entry)
                run.current_step_index = total_steps
                db.commit()
                return

            else:
                raise HTTPException(status_code=400, detail=f"Unsupported workflow step type: {step_type}")

            db.add(run)
            db.commit()

        except HTTPException:
            raise
        except Exception as exc:  # pragma: no cover - defensive catch
            log_entry.status = LOG_STATUS_ABORTED
            log_entry.output_payload = {
                "error": str(exc),
            }
            run.status = RUN_STATUS_PAUSED
            run.last_error = str(exc)
            run.active_log_id = log_entry.id
            db.add(run)
            db.commit()
            raise HTTPException(status_code=500, detail="Workflow step failed") from exc

    if run.current_step_index >= total_steps and run.status not in {RUN_STATUS_COMPLETED, RUN_STATUS_STOPPED}:
        run.status = RUN_STATUS_COMPLETED
        run.completed_at = datetime.utcnow()
        run.active_log_id = None
        db.add(run)
        db.commit()


def _finalize_tool_after_approval(
    *,
    db: Session,
    run: WorkflowRun,
    workflow: Workflow,
    approval: ToolApprovalRequest,
    log_entry: WorkflowRunLog,
) -> None:
    if approval.status == "pending":
        raise HTTPException(status_code=400, detail="Approval is still pending")

    if approval.status == "rejected":
        log_entry.status = LOG_STATUS_ABORTED
        log_entry.output_payload = {
            "state": "rejected",
            "approval_request_id": str(approval.id),
        }
        run.status = RUN_STATUS_STOPPED
        run.waiting_reason = None
        run.active_log_id = None
        run.pending_approval_id = None
        run.last_error = "Tool approval was rejected."
        run.completed_at = datetime.utcnow()
        return

    tool_log = (
        db.query(ToolExecutionLog)
        .filter(ToolExecutionLog.approval_request_id == approval.id)
        .order_by(ToolExecutionLog.created_at.desc())
        .first()
    )

    if tool_log:
        summary_payload = serialize_tool_execution_log(tool_log)
    else:
        summary_payload = {
            "message": "Approval granted but no execution log was recorded.",
        }

    log_entry.status = LOG_STATUS_COMPLETED
    log_entry.output_payload = {
        "state": "approved",
        "approval_request_id": str(approval.id),
        "tool_execution": summary_payload,
    }
    log_entry.tool_execution_id = tool_log.id if tool_log else None

    run.pending_approval_id = None
    run.waiting_reason = None
    run.active_log_id = None
    run.status = RUN_STATUS_RUNNING
    run.current_step_index += 1


def handle_waiting_ask_response(
    *,
    run: WorkflowRun,
    log_entry: WorkflowRunLog,
    response_text: str,
    metadata: Dict[str, Any],
) -> None:
    log_entry.status = LOG_STATUS_COMPLETED
    log_entry.output_payload = {
        "state": "responded",
        "response": response_text,
        "metadata": metadata,
    }
    run.status = RUN_STATUS_RUNNING
    run.waiting_reason = None
    run.active_log_id = None
    run.current_step_index += 1


def store_knowledge(
    *,
    db: Session,
    employee: AIEmployee,
    knowledge_type: str,
    title: str,
    raw_content: str,
    metadata: Optional[Dict[str, Any]] = None,
    knowledge_source_id: Optional[UUID] = None,
    priority: int = 0,
) -> EmployeeKnowledge:
    metadata_payload = dict(metadata or {})
    entry = EmployeeKnowledge(
        employee_id=employee.id,
        org_id=employee.org_id,
        type=knowledge_type,
        title=title,
        raw_content=raw_content,
        metadata_store=metadata_payload,
        knowledge_source_id=knowledge_source_id,
        priority=priority,
    )
    db.add(entry)
    db.flush()
    return entry


def ensure_employee_knowledge_indexed(
    db: Session,
    embedding_service: EmbeddingService,
    employee: AIEmployee,
) -> None:
    entries = (
        db.query(EmployeeKnowledge)
        .filter(
            EmployeeKnowledge.employee_id == employee.id,
        )
        .all()
    )
    indexed = False
    for entry in entries:
        has_chunk = (
            db.query(EmployeeKnowledgeChunk)
            .filter(EmployeeKnowledgeChunk.knowledge_id == entry.id)
            .first()
        )
        if has_chunk:
            continue
        raw_text = entry.raw_content.strip() if entry.raw_content else ""
        if not raw_text:
            continue
        index_knowledge_entry(db=db, embedding_service=embedding_service, entry=entry)
        indexed = True
    if indexed:
        db.commit()


def build_reference_entries(
    retrieved: List[Dict[str, Any]],
    limit: int = 3,
) -> List[Dict[str, Any]]:
    references: List[Dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in retrieved:
        if len(references) >= limit:
            break
        title = (item.get("title") or "Knowledge entry").strip() or "Knowledge entry"
        text = (item.get("text") or "").strip()
        if not text:
            continue
        dedupe_key = (title, text)
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        entry: Dict[str, Any] = {
            "source": title,
            "knowledge_type": item.get("knowledge_type", "unknown"),
            "excerpt": text[:1200],
        }
        if item.get("knowledge_id"):
            entry["knowledge_id"] = item["knowledge_id"]
        if item.get("knowledge_source_id"):
            entry["knowledge_source_id"] = item["knowledge_source_id"]
        if item.get("page_number") is not None:
            entry["page_number"] = item.get("page_number")
        if item.get("paragraph_index") is not None:
            entry["paragraph_index"] = item.get("paragraph_index")
        if item.get("chunk_index") is not None:
            entry["chunk_index"] = item.get("chunk_index")
        if item.get("score") is not None:
            entry["score"] = item.get("score")
        references.append(entry)
    return references


def record_reference_usage(
    *,
    db: Session,
    org_id: UUID,
    employee: AIEmployee,
    query: str,
    references: List[Dict[str, Any]],
    initiated_by_user_id: Optional[UUID] = None,
    task: Optional[Task] = None,
    workflow_run: Optional[WorkflowRun] = None,
) -> Dict[str, Optional[str]]:
    log_entry: Optional[WorkflowRunLog] = None

    reference_record = {
        "query": query,
        "reference_used": references,
        "task_id": str(task.id) if task else None,
        "captured_at": datetime.utcnow().isoformat(),
    }

    knowledge_ids: List[UUID] = []
    for item in references:
        potential_id = item.get("knowledge_id")
        parsed = parse_optional_uuid(str(potential_id)) if potential_id else None
        if parsed:
            knowledge_ids.append(parsed)

    if knowledge_ids:
        now_iso = datetime.utcnow().isoformat()
        entries = (
            db.query(EmployeeKnowledge)
            .filter(EmployeeKnowledge.id.in_(knowledge_ids))
            .all()
        )
        for entry in entries:
            metadata = dict(entry.metadata_store or {})
            metadata["last_retrieved_at"] = now_iso
            entry.metadata_store = metadata
            db.add(entry)

    if workflow_run:
        metadata = workflow_run.metadata_store or {}
        history = metadata.get("reference_used") or []
        history.append(reference_record)
        metadata["reference_used"] = history[-20:]
        workflow_run.metadata_store = metadata

        log_entry = WorkflowRunLog(
            workflow_run_id=workflow_run.id,
            workflow_id=workflow_run.workflow_id,
            step_index=workflow_run.current_step_index,
            step_type="REFERENCE",
            status=LOG_STATUS_COMPLETED,
            input_payload={"query": query},
            output_payload={"reference_used": references},
        )
        db.add(log_entry)
        db.add(workflow_run)

    voice_log = VoiceInteractionLog(
        org_id=org_id,
        employee_id=employee.id,
        initiated_by_user_id=initiated_by_user_id,
        interaction_type="reference",
        task_id=task.id if task else None,
        workflow_run_id=workflow_run.id if workflow_run else None,
        input_transcript=query,
        status="completed",
        metadata_store={
            "reference_used": references,
            "query": query,
        },
    )
    db.add(voice_log)
    db.commit()

    db.refresh(voice_log)
    if log_entry:
        db.refresh(log_entry)

    return {
        "reference_log_id": str(voice_log.id),
        "workflow_run_log_id": str(log_entry.id) if log_entry else None,
    }


def get_employee_tool_details(
    db: Session,
    employee_id: UUID,
    org_id: UUID,
) -> tuple[List[Dict[str, Any]], List[str]]:
    assignments = (
        db.query(EmployeeToolAssignment, ToolDefinition)
        .join(ToolDefinition, EmployeeToolAssignment.tool_id == ToolDefinition.id)
        .filter(
            EmployeeToolAssignment.employee_id == employee_id,
            EmployeeToolAssignment.org_id == org_id,
        )
        .order_by(ToolDefinition.name.asc())
        .all()
    )

    results: List[Dict[str, Any]] = []
    tool_ids: List[str] = []
    for assignment, tool in assignments:
        results.append(
            {
                "id": str(tool.id),
                "name": tool.name,
                "description": tool.description,
                "allowed_operations": tool.allowed_operations or [],
                "blocked_operations": tool.blocked_operations or [],
                "risk_level": tool.risk_level,
                "approval_required": bool(tool.approval_required),
                "assigned_at": assignment.assigned_at.isoformat()
                if assignment.assigned_at
                else None,
            }
        )
        tool_ids.append(str(tool.id))

    return results, tool_ids


def build_tool_suggestions(
    task_description: str,
    tool_details: List[Dict[str, Any]],
) -> List[Dict[str, str]]:
    normalized_task = task_description.lower()

    ranked: List[tuple[float, Dict[str, Any]]] = []
    for tool in tool_details:
        score = 0.0
        allowed_ops = [item.lower() for item in tool.get("allowed_operations", []) if item]
        blocked_ops = [item.lower() for item in tool.get("blocked_operations", []) if item]

        for op in allowed_ops:
            if op and op in normalized_task:
                score += 3.0

        for op in blocked_ops:
            if op and op in normalized_task:
                score -= 1.5

        risk_level = tool.get("risk_level", "medium")
        if risk_level == "low":
            score += 1.0
        elif risk_level == "high":
            score -= 1.0

        if tool.get("approval_required"):
            score -= 0.5

        ranked.append((score, tool))

    ranked.sort(key=lambda item: (item[0], item[1]["risk_level"]), reverse=True)

    selected_tools: List[Dict[str, Any]] = [tool for score, tool in ranked if score > 0]
    if not selected_tools and ranked:
        selected_tools = [ranked[0][1]]

    suggestions: List[Dict[str, str]] = []
    for tool in selected_tools[:3]:
        allowed_list = tool.get("allowed_operations") or []
        allowed_fragment = (
            ", ".join(allowed_list)
            if allowed_list
            else "the responsibilities described"
        )
        reason = (
            f"{tool['name']} is suited to this task because {allowed_fragment} "
            f"aligns with the request. {tool['description']}"
        )
        suggestions.append(
            {
                "tool_id": tool["id"],
                "tool_name": tool["name"],
                "reason": reason,
                "risk_level": tool.get("risk_level", "medium"),
                "approval_required": "yes" if tool.get("approval_required") else "no",
            }
        )

    return suggestions


def normalize_risk_level(value: Optional[str]) -> str:
    candidate = (value or "").strip().lower()
    if candidate in VALID_TOOL_RISK_LEVELS:
        return candidate
    return "medium"


def ensure_operation_allowed(tool: ToolDefinition, operation: str) -> None:
    normalized_operation = operation.strip()
    allowed = [item.strip() for item in tool.allowed_operations or []]
    blocked = [item.strip() for item in tool.blocked_operations or []]

    if normalized_operation not in allowed:
        raise HTTPException(status_code=403, detail="Requested operation is not allowed for this tool")

    if normalized_operation in blocked:
        raise HTTPException(status_code=403, detail="Requested operation is explicitly blocked")


def record_tool_execution(
    db: Session,
    *,
    employee: AIEmployee,
    tool: ToolDefinition,
    operation: str,
    status: str,
    parameters: Dict[str, Any],
    summary: Optional[str] = None,
    result_payload: Optional[Dict[str, Any]] = None,
    approval_request: Optional[ToolApprovalRequest] = None,
) -> ToolExecutionLog:
    log_entry = ToolExecutionLog(
        employee_id=employee.id,
        org_id=employee.org_id,
        tool_id=tool.id,
        tool_name=tool.name,
        risk_level=normalize_risk_level(tool.risk_level),
        approval_required=bool(tool.approval_required),
        status=status.lower(),
        operation=operation,
        input_params=parameters,
        result_summary=summary,
        result_payload=result_payload,
        approval_request_id=approval_request.id if approval_request else None,
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)
    return log_entry


def extract_pdf_text(upload: UploadFile) -> tuple[str, int]:
    if upload.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="File must be a PDF")

    if PdfReader is None:
        raise HTTPException(status_code=500, detail="PDF support requires the PyPDF2 package")

    file_bytes = upload.file.read()
    upload.file.seek(0)

    try:
        reader = PdfReader(BytesIO(file_bytes))
    except Exception as exc:  # pragma: no cover - third party dependency
        raise HTTPException(status_code=400, detail="Unable to read PDF") from exc

    pages_text: List[str] = []
    for page_index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        cleaned = text.strip()
        if not cleaned:
            continue
        pages_text.append(f"[[PAGE:{page_index}]]\n{cleaned}")

    combined = "\n\n".join([chunk for chunk in pages_text if chunk]).strip()
    return combined, len(reader.pages)


def derive_title(default_title: str, candidate: Optional[str]) -> str:
    if candidate and candidate.strip():
        return candidate.strip()
    return default_title


def filename_to_title(filename: Optional[str]) -> str:
    if not filename:
        return "Uploaded document"
    stem, _ = os.path.splitext(filename)
    return stem or "Uploaded document"


def build_guided_text(payload: GuidedOnboardingRequest) -> str:
    return (
        "Responsibilities:\n"
        f"{payload.responsibilities.strip()}\n\n"
        "Boundaries:\n"
        f"{payload.boundaries.strip()}\n\n"
        "Preferred Tools:\n"
        f"{payload.preferred_tools.strip()}\n\n"
        "Risk Tolerance:\n"
        f"{payload.risk_tolerance.strip()}"
    )


def build_template_text(role: str) -> str:
    sections = [
        f"Role: {role}",
        "Mission: Establish baseline coverage for core responsibilities.",
        "Daily Focus: Track required inputs, checkpoints, and reporting cadence.",
        "Escalation: Document when to involve managers or subject matter experts.",
        "Limitations: Note unavailable actions until future approvals.",
    ]
    return "\n\n".join(sections)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/workflows", status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreateMinimal,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(payload.employee_id, org_id, db)

    workflow = Workflow(
        org_id=org_id,
        employee_id=employee.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        steps=payload.steps,
        status=WORKFLOW_STATUS_ENABLED,
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return {
        "id": str(workflow.id),
        "name": workflow.name,
        "description": workflow.description,
        "employee_id": str(workflow.employee_id),
        "steps": workflow.steps,
        "status": workflow.status,
    }


@app.post("/tasks", status_code=status.HTTP_201_CREATED)
def create_task_endpoint(
    payload: TaskCreateMinimal,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(payload.employee_id, org_id, db)

    task = Task(
        workspace_id=employee.workspace_id,
        employee_id=employee.id,
        workflow_id=payload.workflow_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        status="planning",
        priority="medium",
        task_type=payload.task_type,
    )
    db.add(task)
    db.flush()
    ensure_plan_state(db=db, task=task, employee=employee)
    db.commit()
    db.refresh(task)
    return serialize_task(task)


@app.get("/tasks")
def list_tasks_endpoint(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    workspace_scope = current_workspace_id(auth)
    tasks = (
        db.query(Task)
        .join(AIEmployee, Task.employee_id == AIEmployee.id)
        .filter(AIEmployee.org_id == org_id)
        .order_by(Task.created_at.desc())
    )
    if workspace_scope:
        tasks = tasks.filter(AIEmployee.workspace_id == workspace_scope)
    tasks = tasks.all()
    return [serialize_task(task) for task in tasks]


@app.get("/artifacts")
def list_artifacts_endpoint(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    workspace_scope = current_workspace_id(auth)
    artifacts = (
        db.query(TaskArtifact)
        .join(AIEmployee, TaskArtifact.employee_id == AIEmployee.id)
        .filter(TaskArtifact.org_id == org_id)
        .order_by(TaskArtifact.created_at.desc())
    )
    if workspace_scope:
        artifacts = artifacts.filter(AIEmployee.workspace_id == workspace_scope)
    artifacts = artifacts.all()
    return [
        {
            "id": str(item.id),
            "task_id": str(item.task_id),
            "employee_id": str(item.employee_id),
            "name": item.artifact_type,
            "artifact_type": item.artifact_type,
            "content": item.content,
            "metadata": item.metadata_store or {},
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in artifacts
    ]


@app.get("/logs")
def list_logs_endpoint(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    workspace_scope = current_workspace_id(auth)
    logs = (
        db.query(TaskLog)
        .join(Task, TaskLog.task_id == Task.id)
        .join(AIEmployee, Task.employee_id == AIEmployee.id)
        .filter(AIEmployee.org_id == org_id)
        .order_by(TaskLog.created_at.desc())
    )
    if workspace_scope:
        logs = logs.filter(AIEmployee.workspace_id == workspace_scope)
    logs = logs.all()
    return [
        {
            "id": str(log.id),
            "task_id": str(log.task_id),
            "event": log.event,
            "message": log.event,
            "type": "task_execution",
            "status": (log.payload or {}).get("status"),
            "timestamp": log.created_at.isoformat() if log.created_at else None,
            "created_at": log.created_at.isoformat() if log.created_at else None,
            "payload": log.payload or {},
        }
        for log in logs
    ]


@app.post("/triggers", status_code=status.HTTP_201_CREATED)
def create_trigger_endpoint(
    payload: TriggerCreateMinimal,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(payload.employee_id, org_id, db)

    task_ref: Optional[Task] = None
    if payload.task_id:
        task_ref = load_task_for_org(payload.task_id, org_id, db)
        if task_ref.employee_id != employee.id:
            raise HTTPException(status_code=403, detail="Task does not belong to this employee")

    trigger = Trigger(
        org_id=org_id,
        employee_id=employee.id,
        type=payload.type.strip(),
        condition=payload.condition.strip(),
        task_id=task_ref.id if task_ref else None,
        enabled=payload.enabled,
        metadata_store=payload.metadata,
    )
    db.add(trigger)
    db.commit()
    db.refresh(trigger)
    return serialize_trigger(trigger)


class SignupRequest(BaseModel):
    email: str
    password: str
    org_name: str
    full_name: Optional[str] = None
    workspace_name: Optional[str] = None
    employee_count: Optional[int] = None
    industry: Optional[str] = None


@app.post("/signup")
def signup(
    payload: SignupRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already exists")

    org = Organization(
        name=payload.org_name,
        workspace_name=payload.workspace_name,
        employee_count=payload.employee_count,
        industry=payload.industry,
    )
    db.add(org)
    db.commit()
    db.refresh(org)

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        org_id=org.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    ws_name = payload.workspace_name or f"{org.name} Workspace"
    workspace = Workspace(org_id=org.id, name=ws_name, status="active")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)

    token = create_access_token(
        {
            "user_id": str(user.id),
            "org_id": str(org.id),
            "workspace_id": str(workspace.id),
        }
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "workspace_id": str(workspace.id),
    }


@app.get("/users/me")
def get_me(
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    return {
        "id": auth["user_id"],
        "email": auth.get("email", ""),
        "name": auth.get("email", "").split("@")[0],
        "role": auth.get("role", "member"),
        "org_id": auth["org_id"],
        "workspace_id": auth.get("workspace_id"),
    }


@app.post("/auth/login")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    workspace = (
        db.query(Workspace)
        .filter(
            Workspace.org_id == user.org_id,
            Workspace.status == "active",
        )
        .order_by(Workspace.created_at.asc())
        .first()
    )
    if workspace is None:
        workspace = Workspace(org_id=user.org_id, name="Default Workspace", status="active")
        db.add(workspace)
        db.commit()
        db.refresh(workspace)

    token = create_access_token(
        {
            "user_id": str(user.id),
            "org_id": str(user.org_id),
            "workspace_id": str(workspace.id),
        }
    )
    
    # 📊 AUDIT LOG: Record successful login
    from backend.services.audit_service import log_action
    try:
        log_action(
            db=db,
            org_id=str(user.org_id),
            user_id=str(user.id),
            employee_id=None,
            action_type="auth",
            action_name="login",
            status="success",
        )
    except Exception as e:
        # Don't fail login if audit logging fails
        print(f"⚠️ Failed to log login audit: {e}")
    
    return {
        "access_token": token,
        "token_type": "bearer",
        "workspace_id": str(workspace.id),
    }


@app.post("/tools", status_code=status.HTTP_201_CREATED)
def create_tool_definition(
    payload: ToolDefinitionRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    name = payload.name.strip()
    description = payload.description.strip()
    if not name or not description:
        raise HTTPException(status_code=400, detail="Tool name and description are required")

    normalized_risk = payload.risk_level.strip().lower()
    if normalized_risk not in VALID_TOOL_RISK_LEVELS:
        raise HTTPException(status_code=400, detail="Risk level must be low, medium, or high")

    existing = (
        db.query(ToolDefinition)
        .filter(func.lower(ToolDefinition.name) == name.lower())
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Tool with this name already exists")

    allowed_ops = [item.strip() for item in payload.allowed_operations if item.strip()]
    blocked_ops = [item.strip() for item in payload.blocked_operations if item.strip()]

    overlap = set(op.lower() for op in allowed_ops) & set(op.lower() for op in blocked_ops)
    if overlap:
        raise HTTPException(status_code=400, detail="Allowed and blocked operations cannot overlap")

    executor_key = payload.executor_key.strip() if payload.executor_key and payload.executor_key.strip() else None

    tool = ToolDefinition(
        name=name,
        description=description,
        allowed_operations=allowed_ops,
        blocked_operations=blocked_ops,
        risk_level=normalized_risk,
        approval_required=payload.approval_required,
        executor_key=executor_key,
    )
    db.add(tool)
    db.commit()
    db.refresh(tool)
    return serialize_tool(tool)


@app.get("/tools")
def list_tool_definitions(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    tools = db.query(ToolDefinition).order_by(ToolDefinition.name.asc()).all()
    return [serialize_tool(tool) for tool in tools]


@app.get("/tools/{tool_id}/operations")
def list_tool_operations(
    tool_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    tool = load_tool(tool_id, db)
    operations = (
        db.query(ToolOperation)
        .filter(ToolOperation.tool_id == tool.id)
        .all()
    )
    operations.sort(key=lambda op: (risk_sort_key(op.risk_level), op.operation_name.lower()))
    return {
        "tool": serialize_tool(tool),
        "operations": [serialize_tool_operation(operation) for operation in operations],
    }


@app.post("/tools/{tool_id}/execute")
def execute_tool_placeholder(
    tool_id: UUID,
    payload: ToolExecutionRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, str]:
    # Day 8 supports execution only through employee-scoped endpoints
    load_tool(tool_id, db)
    ensure_tool_execution_allowed()
    return {"detail": "Use the employee-specific tool execution endpoint."}


def resolve_autonomy_mode_from_level(level: Optional[str]) -> str:
    value = (level or "").strip().lower()
    if value in {"supervised", "always_ask", "low"}:
        return "always_ask"
    if value in {"semi", "semi-autonomous", "semi_autonomous", "medium", "ask_on_risk"}:
        return "ask_on_risk"
    if value in {"autonomous", "high", "ask_on_exception", "auto_future"}:
        return "ask_on_exception"
    return "always_ask"


def build_open_employee_prompt(role: str, instructions: Optional[str]) -> str:
    cleaned_instructions = (instructions or "").strip()
    if cleaned_instructions:
        return cleaned_instructions
    return (
        f"You are an AI employee working as {role}. "
        "Follow user instructions precisely, keep outputs clear, and ask for clarification when needed."
    )


@app.post("/employees", status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreateRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    profile: Optional[EmployeeTrainingProfile] = None
    if payload.training_profile_id:
        profile = require_training_profile_access(db, auth, payload.training_profile_id)

    role = (payload.role or "").strip()
    if not role and profile:
        role = (profile.role or "").strip()

    if not role:
        raise HTTPException(status_code=400, detail="Role is required")

    workspace_id = payload.workspace_id
    if profile and profile.workspace_id:
        if workspace_id and workspace_id != profile.workspace_id:
            raise HTTPException(status_code=400, detail="workspace_id must match training profile workspace")
        workspace_id = profile.workspace_id
    elif workspace_id:
        require_workspace_access(db, auth, workspace_id)

    workspace_scope = current_workspace_id(auth)
    if workspace_scope:
        if not workspace_id:
            workspace_id = workspace_scope
        elif workspace_id != workspace_scope:
            raise HTTPException(status_code=403, detail="Workspace access denied")

    profile_instructions = (profile.instructions or "").strip() if profile and profile.instructions else None
    explicit_instructions = (payload.instructions or "").strip() if payload.instructions else None

    system_prompt = (
        payload.system_prompt.strip()
        if payload.system_prompt and payload.system_prompt.strip()
        else build_open_employee_prompt(role, explicit_instructions or profile_instructions)
    )

    requested_autonomy = (payload.autonomy_level or "").strip()
    if not requested_autonomy and profile and profile.autonomy_level:
        requested_autonomy = (profile.autonomy_level or "").strip()
    if not requested_autonomy:
        requested_autonomy = "supervised"

    permissions_payload = {
        "autonomy_level": requested_autonomy,
        "instructions": explicit_instructions or profile_instructions,
    }

    employee = AIEmployee(
        org_id=org_id,
        workspace_id=workspace_id,
        name=(payload.name.strip() if payload.name and payload.name.strip() else None),
        role=role,
        system_prompt=system_prompt,
        training_profile_id=(profile.id if profile else None),
        status="active",
        tools=[],
        permissions=permissions_payload,
        personality=payload.personality,
        department=payload.department,
        job_level=payload.job_level,
    )
    db.add(employee)
    db.flush()

    # Save team members
    if payload.team_members:
        from backend.models.employee_team_member import EmployeeTeamMember
        for tm in payload.team_members:
            db.add(EmployeeTeamMember(
                employee_id=employee.id,
                org_id=org_id,
                member_name=tm.member_name,
                member_email=tm.member_email,
                member_job_title=tm.member_job_title,
            ))

    requested_tools = [str(value).strip() for value in (payload.tools or []) if str(value).strip()]
    unresolved_tools: List[str] = []
    assigned_tool_ids: List[str] = []
    assigned_provider_names: List[str] = []
    seen_tool_ids: set[str] = set()
    seen_providers: set[str] = set()
    for tool_input in requested_tools:
        tool_record: Optional[ToolDefinition] = None
        try:
            tool_uuid = UUID(tool_input)
            tool_record = db.query(ToolDefinition).filter(ToolDefinition.id == tool_uuid).first()
        except (ValueError, TypeError):
            tool_record = (
                db.query(ToolDefinition)
                .filter(func.lower(ToolDefinition.name) == tool_input.lower())
                .first()
            )

        if tool_record:
            tool_id_str = str(tool_record.id)
            if tool_id_str not in seen_tool_ids:
                seen_tool_ids.add(tool_id_str)
                assigned_tool_ids.append(tool_id_str)
                existing_assignment = (
                    db.query(EmployeeToolAssignment)
                    .filter(
                        EmployeeToolAssignment.employee_id == employee.id,
                        EmployeeToolAssignment.org_id == employee.org_id,
                        EmployeeToolAssignment.tool_id == tool_record.id,
                    )
                    .first()
                )
                if not existing_assignment:
                    db.add(
                        EmployeeToolAssignment(
                            employee_id=employee.id,
                            org_id=employee.org_id,
                            tool_id=tool_record.id,
                        )
                    )
        else:
            unresolved_tools.append(tool_input)

        # Always track provider name for the brain's tool filtering
        provider_name = tool_input.lower().strip()
        if provider_name not in seen_providers:
            seen_providers.add(provider_name)
            assigned_provider_names.append(provider_name)

    # Store provider names — these are what the agent brain uses for filtering
    employee.tools = assigned_provider_names

    requested_sources = [str(value).strip() for value in (payload.knowledge_sources or []) if str(value).strip()]
    attached_sources: List[str] = []
    seen_source_keys: set[str] = set()
    for source_input in requested_sources:
        source_record: Optional[KnowledgeSource] = None
        try:
            source_uuid = UUID(source_input)
            source_record = (
                db.query(KnowledgeSource)
                .filter(KnowledgeSource.id == source_uuid, KnowledgeSource.org_id == employee.org_id)
                .first()
            )
        except (ValueError, TypeError):
            source_record = (
                db.query(KnowledgeSource)
                .filter(
                    KnowledgeSource.org_id == employee.org_id,
                    func.lower(KnowledgeSource.source_uri) == source_input.lower(),
                )
                .first()
            )

        if not source_record:
            source_record = register_knowledge_source(
                db=db,
                org_id=employee.org_id,
                source_type="doc",
                source_uri=source_input,
            )

        source_key = str(source_record.id)
        if source_key in seen_source_keys:
            continue
        seen_source_keys.add(source_key)
        attached_sources.append(source_key)

        store_knowledge(
            db=db,
            employee=employee,
            knowledge_type=resolve_entry_type_for_source(source_record.type),
            title=derive_title(source_record.source_uri, None),
            raw_content="",
            metadata={
                "source_uri": source_record.source_uri,
                "attached_via": "employee_create",
            },
            knowledge_source_id=source_record.id,
            priority=0,
        )

    employee.permissions = {
        **(employee.permissions or {}),
        "requested_tools": requested_tools,
        "unresolved_tools": unresolved_tools,
        "knowledge_sources": attached_sources,
    }

    policy = ensure_autonomy_policy_record(db, employee.id)
    policy.mode = resolve_autonomy_mode_from_level(requested_autonomy)
    policy.requires_artifact = True
    db.add(policy)

    db.add(employee)
    db.commit()
    db.refresh(employee)
    return serialize_employee(employee)


@app.get("/employees")
def list_employees(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    workspace_scope = current_workspace_id(auth)
    employees = (
        db.query(AIEmployee)
        .filter(AIEmployee.org_id == org_id)
        .order_by(AIEmployee.created_at.asc())
    )
    if workspace_scope:
        employees = employees.filter(AIEmployee.workspace_id == workspace_scope)
    employees = employees.all()
    return [serialize_employee(employee) for employee in employees]


@app.get("/employees/{employee_id}")
def get_employee(
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    return serialize_employee(employee)


@app.post("/employees/{employee_id}/tasks", status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreateRequest,
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    normalized_status = payload.status.strip().lower()
    if normalized_status not in TASK_STATUS_VALUES:
        raise HTTPException(status_code=400, detail="Status is not supported")

    normalized_priority = payload.priority.strip().lower()
    if normalized_priority not in TASK_PRIORITY_VALUES:
        raise HTTPException(status_code=400, detail="Priority is not supported")

    workflow_id = payload.workflow_id
    if workflow_id:
        # ensure workflow belongs to this employee/org
        workflow = (
            db.query(Workflow)
            .filter(Workflow.id == workflow_id, Workflow.org_id == org_id, Workflow.employee_id == employee.id)
            .first()
        )
        if not workflow:
            raise HTTPException(status_code=404, detail="Workflow not found for this employee")

    task = Task(
        workspace_id=employee.workspace_id,
        employee_id=employee.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        status=normalized_status,
        priority=normalized_priority,
        workflow_id=workflow_id,
    )

    db.add(task)
    db.flush()
    ensure_plan_state(db=db, task=task, employee=employee)
    db.commit()
    db.refresh(task)
    return serialize_task(task)


@app.post("/employees/{employee_id}/triggers", status_code=status.HTTP_201_CREATED)
def create_trigger(
    payload: TriggerCreateRequest,
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    trigger_type = payload.type.strip().lower()
    if trigger_type not in {"time", "event", "manual"}:
        raise HTTPException(status_code=400, detail="Trigger type must be time, event, or manual")

    condition = payload.condition.strip()
    if not condition:
        raise HTTPException(status_code=400, detail="condition is required")

    task_ref: Optional[Task] = None
    if payload.task_id:
        task_ref = load_task_for_org(payload.task_id, org_id, db)
        if task_ref.employee_id != employee.id:
            raise HTTPException(status_code=403, detail="Task does not belong to this employee")

    trigger = Trigger(
        org_id=org_id,
        employee_id=employee.id,
        type=trigger_type,
        condition=condition,
        task_id=task_ref.id if task_ref else None,
        enabled=bool(payload.enabled),
    )
    db.add(trigger)
    db.commit()
    db.refresh(trigger)

    return serialize_trigger(trigger)


@app.get("/employees/{employee_id}/triggers")
def list_triggers(
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    triggers = (
        db.query(Trigger)
        .filter(
            Trigger.org_id == org_id,
            Trigger.employee_id == employee.id,
        )
        .order_by(Trigger.created_at.desc())
        .all()
    )
    return [serialize_trigger(trigger) for trigger in triggers]


@app.post("/triggers/{trigger_id}/fire")
def fire_trigger(
    trigger_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    user_id = parse_optional_uuid(auth.get("user_id"))
    trigger = load_trigger(trigger_id, org_id, db)

    if not trigger.enabled:
        raise HTTPException(status_code=400, detail="Trigger is disabled")

    employee = load_employee(trigger.employee_id, org_id, db)
    ensure_employee_not_blocked(employee, db, org_id)

    event_metadata = {
        "type": trigger.type,
        "condition": trigger.condition,
        "fired_via": "manual_endpoint",
    }

    event = TriggerEvent(
        trigger_id=trigger.id,
        org_id=org_id,
        employee_id=employee.id,
        fired_by_user_id=user_id,
        metadata_store=event_metadata,
    )
    db.add(event)

    employee.runtime_state = "active"
    employee.current_focus = f"Triggered: {trigger.type}:{trigger.condition}"[:255]
    db.add(employee)
    db.commit()
    db.refresh(event)
    db.refresh(employee)

    result = None
    if trigger.task_id:
        task = load_task_for_org(trigger.task_id, org_id, db)
        result = run_action_executor(task, employee, org_id, db)

    return {
        "trigger": serialize_trigger(trigger),
        "event": serialize_trigger_event(event),
        "employee": serialize_employee(employee),
        "result": result,
    }


@app.get("/employees/{employee_id}/tasks")
def list_tasks_for_employee(
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    tasks = (
        db.query(Task)
        .filter(Task.employee_id == employee.id)
        .order_by(Task.created_at.desc())
        .all()
    )
    return [serialize_task(task) for task in tasks]


@app.get("/tasks/{task_id}/artifacts")
def list_task_artifacts(
    task_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    task = load_task_for_org(task_id, org_id, db)
    artifacts = db.query(TaskArtifact).filter(TaskArtifact.task_id == task.id).order_by(TaskArtifact.created_at.asc()).all()
    return [
        {
            "id": str(a.id),
            "artifact_type": a.artifact_type,
            "content": a.content,
            "metadata": a.metadata_store or {},
            "created_at": a.created_at.isoformat(),
        }
        for a in artifacts
    ]


@app.get("/plans/{task_id}")
def get_plan_for_task_endpoint(
    task_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    task = load_task_for_org(task_id, org_id, db)
    employee = load_employee(task.employee_id, org_id, db)
    plan = ensure_plan_state(db=db, task=task, employee=employee)
    db.commit()
    db.refresh(plan)
    return serialize_plan(plan)


@app.post("/employees/{employee_id}/kill")
def kill_employee(
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    employee.killed = True
    employee.runtime_state = "killed"
    db.add(employee)
    db.commit()
    db.refresh(employee)
    return {"employee": serialize_employee(employee), "killed": True}


@app.get("/health/employee/{employee_id}")
def employee_health(
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    return get_health_summary(employee)


@app.get("/tasks/{task_id}")
def get_task(
    task_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    task = load_task_for_org(task_id, org_id, db)
    return serialize_task(task)


@app.post("/tasks/{task_id}/advance", status_code=status.HTTP_201_CREATED)
def advance_task(
    task_id: UUID,
    payload: TaskAdvanceRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    task = load_task_for_org(task_id, org_id, db)
    employee = load_employee(task.employee_id, org_id, db)

    if task.status not in {"planning", "waiting", "approval_required"}:
        raise HTTPException(status_code=400, detail="Task is not eligible for advance")

    result = run_action_executor(task, employee, org_id, db)
    return {"result": result, "task": serialize_task(task)}


@app.post("/tasks/{task_id}/resume")
def resume_task(
    task_id: UUID,
    payload: ResumePayload,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    task = load_task_for_org(task_id, org_id, db)
    employee = load_employee(task.employee_id, org_id, db)
    if task.status not in {"waiting", "approval_required"}:
        raise HTTPException(status_code=400, detail="Task is not in a resumable state")

    resume_metadata: Dict[str, Any] = {}
    note_parts: List[str] = []
    approval: Optional[Approval] = None
    run_after_resume = True

    if task.status == "waiting":
        expected_condition = (task.wait_condition or "").strip()
        provided_condition = (payload.condition or "").strip()
        if expected_condition and not provided_condition:
            raise HTTPException(status_code=400, detail="Condition is required to resume this task")
        if expected_condition and expected_condition.lower() != provided_condition.lower():
            raise HTTPException(status_code=400, detail="Provided condition does not satisfy waiting requirement")

        previous_reason = task.wait_reason or "waiting"
        resume_metadata = {
            "previous_reason": previous_reason,
            "previous_condition": expected_condition or "unspecified",
            "provided_condition": provided_condition or "unspecified",
        }
        note_parts.extend(
            [
                f"Resumed after {previous_reason}.",
                f"Condition satisfied: {provided_condition or 'unspecified'}.",
            ]
        )
        clear_wait_state(task=task, employee=employee)
        task.task_type = "general"
    else:  # approval_required
        approval = (
            db.query(Approval)
            .filter(Approval.task_id == task.id)
            .order_by(Approval.created_at.desc())
            .first()
        )
        if not approval or approval.status != "pending":
            raise HTTPException(status_code=400, detail="No pending approval to resume")
        if payload.approval not in {"approve", "reject"}:
            raise HTTPException(status_code=400, detail="Approval decision is required")

        decision = "approved" if payload.approval == "approve" else "rejected"
        approval.status = decision
        approval.decided_at = datetime.utcnow()
        approval.decided_by = UUID(auth["user_id"])
        db.add(approval)

        note_parts.append(f"Approval decision recorded: {decision}.")
        resume_metadata = {"approval": decision}

        if decision != "approved":
            update_task_status(task, "blocked")
            task.task_type = "general"
            run_after_resume = False

        task.wait_reason = None
        task.wait_condition = None
        task.task_type = "general"

    if payload.note:
        note_parts.append(f"Context: {payload.note}")

    employee.last_action_at = datetime.utcnow()
    employee.current_focus = task.title

    note = create_status_note(
        db=db,
        employee=employee,
        org_id=org_id,
        task=task,
        title=f"Task {task.title} resumed",
        content=" ".join(note_parts) or "Task resumed",
        kind="resume",
    )

    db.add(task)
    db.add(employee)
    db.add(note)
    db.commit()
    db.refresh(task)
    db.refresh(employee)
    db.refresh(note)
    if approval:
        db.refresh(approval)

    response: Dict[str, Any] = {
        "task": serialize_task(task),
        "employee": serialize_employee(employee),
        "artifact": {"type": "status_note", "id": str(note.id)},
        "resume": resume_metadata,
    }
    if approval:
        response["approval"] = {"id": str(approval.id), "status": approval.status}

    if not run_after_resume:
        return response

    result = run_action_executor(task, employee, org_id, db)
    response["result"] = result
    return response


@app.post("/employees/{employee_id}/agent/run")
def run_autonomous_agent_cycle(
    employee_id: UUID,
    payload: AgentRunRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    result = agent_brain.run(
        db=db,
        employee=employee,
        query=payload.input or "",
        user_id=auth.get("user_id", auth.get("sub", "system")),
        org_id=str(org_id),
        workspace_id=str(payload.workspace_id),
    )
    return result


@app.post("/employees/{employee_id}/run-loop")
def run_manual_autonomy_loop(
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    ensure_employee_not_blocked(employee, db, org_id)
    enforce_rate_limits(db, employee, org_id)

    active_task = (
        db.query(Task)
        .filter(Task.employee_id == employee.id, Task.status == "active")
        .order_by(Task.created_at.asc())
        .first()
    )
    if not active_task:
        return {"detail": "No active tasks to process"}

    decision = (
        db.query(TaskDecision)
        .filter(TaskDecision.task_id == active_task.id)
        .order_by(TaskDecision.decided_at.desc())
        .first()
    )
    if not decision:
        raise HTTPException(status_code=400, detail="No recorded decision for the active task")

    action_record: Dict[str, Any]
    artifact: Optional[Dict[str, str]] = None
    next_status = "waiting"

    if decision.decision_type == "run_workflow":
        if not active_task.workflow_id:
            raise HTTPException(status_code=400, detail="Task has no workflow to run")

        workflow = load_workflow(active_task.workflow_id, org_id, db)
        if workflow.status != WORKFLOW_STATUS_ENABLED:
            raise HTTPException(status_code=400, detail="Workflow is disabled")

        run = WorkflowRun(
            workflow_id=workflow.id,
            org_id=org_id,
            employee_id=employee.id,
            status=RUN_STATUS_PENDING,
            current_step_index=0,
            metadata_store={
                "task_id": str(active_task.id),
                "decision_id": str(decision.id),
            },
            created_by_user_id=parse_optional_uuid(auth.get("user_id")),
        )
        db.add(run)
        db.flush()

        advance_workflow_run(db=db, run=run, workflow=workflow, employee=employee, org_id=org_id)
        db.refresh(run)

        # Try to detect a draft artifact produced by the run
        draft_log = (
            db.query(WorkflowRunLog)
            .filter(WorkflowRunLog.workflow_run_id == run.id, WorkflowRunLog.draft_id.isnot(None))
            .order_by(WorkflowRunLog.created_at.desc())
            .first()
        )
        if draft_log and draft_log.draft_id:
            artifact = {"type": "draft", "id": str(draft_log.draft_id)}

        action_record = {
            "type": "workflow_run",
            "workflow_run_id": str(run.id),
            "status": run.status,
        }
        if artifact:
            action_record["artifact"] = artifact

        if run.status in {RUN_STATUS_COMPLETED, RUN_STATUS_STOPPED, RUN_STATUS_CANCELLED}:
            next_status = "completed"
        elif run.status in {RUN_STATUS_PAUSED, RUN_STATUS_PENDING, RUN_STATUS_RUNNING}:
            next_status = "waiting"

    elif decision.decision_type == "ask_question":
        knowledge = EmployeeKnowledge(
            employee_id=employee.id,
            org_id=org_id,
            type=GUIDED_KNOWLEDGE_TYPE,
            title=f"Question: {active_task.title}",
            raw_content=decision.reason,
            metadata_store={
                "task_id": str(active_task.id),
                "decision_id": str(decision.id),
                "kind": "question",
            },
        )
        db.add(knowledge)
        db.flush()

        artifact = {"type": "question", "id": str(knowledge.id)}
        action_record = {
            "type": "question",
            "knowledge_id": str(knowledge.id),
        }
        action_record["artifact"] = artifact
        set_wait_state(
            task=active_task,
            employee=employee,
            wait_reason="waiting_for_information",
            wait_condition="information_provided",
        )

    elif decision.decision_type == "wait":
        note = create_status_note(
            db=db,
            employee=employee,
            org_id=org_id,
            task=active_task,
            title=f"Task {active_task.title} deferred",
            content="Decision indicates waiting; no action performed.",
            kind="status_note",
        )
        artifact = {"type": "status_note", "id": str(note.id)}
        action_record = {
            "type": "wait",
            "note": "Decision indicates to wait; no action performed.",
        }
        action_record["artifact"] = artifact
        next_status = "waiting"
        set_wait_state(
            task=active_task,
            employee=employee,
            wait_reason="waiting_for_time",
            wait_condition="manual_resume",
        )

    elif decision.decision_type == "request_approval":
        note = create_status_note(
            db=db,
            employee=employee,
            org_id=org_id,
            task=active_task,
            title=f"Approval requested for {active_task.title}",
            content="Decision requests human approval before action; no automation executed.",
            kind="approval_request",
        )
        artifact = {"type": "approval_request", "id": str(note.id)}
        action_record = {
            "type": "request_approval",
            "note": "Decision requests human approval before action; no automation executed.",
        }
        action_record["artifact"] = artifact
        next_status = "waiting"
        set_wait_state(
            task=active_task,
            employee=employee,
            wait_reason="waiting_for_approval",
            wait_condition="approval_granted",
        )

    else:
        raise HTTPException(status_code=400, detail="Unsupported decision type")

    if artifact is None:
        db.rollback()
        raise HTTPException(status_code=400, detail="NO_ARTIFACT_CREATED")

    register_action(db, employee, artifact_created=artifact is not None)

    # If we already set waiting state, keep it; otherwise mark active + idle
    if active_task.status != "waiting":
        update_task_status(active_task, next_status)
        employee.runtime_state = "idle"
    else:
        employee.runtime_state = "waiting"
    employee.last_action_at = datetime.utcnow()
    employee.current_focus = active_task.title
    db.add(active_task)
    db.add(employee)
    db.commit()
    db.refresh(active_task)
    db.refresh(employee)

    return {
        "task": serialize_task(active_task),
        "decision": serialize_task_decision(decision),
        "action": action_record,
        "artifact": artifact,
        "employee": serialize_employee(employee),
    }


@app.post("/employees/{employee_id}/activate")
def activate_employee(
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, str]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    if employee.status == "active":
        return {"id": str(employee.id), "status": "active"}

    knowledge_count = (
        db.query(EmployeeKnowledge)
        .filter(
            EmployeeKnowledge.employee_id == employee.id,
            EmployeeKnowledge.org_id == org_id,
        )
        .count()
    )
    workflow_count = (
        db.query(Workflow)
        .filter(
            Workflow.employee_id == employee.id,
            Workflow.org_id == org_id,
        )
        .count()
    )
    tool_assignment_count = (
        db.query(EmployeeToolAssignment)
        .filter(
            EmployeeToolAssignment.employee_id == employee.id,
            EmployeeToolAssignment.org_id == org_id,
        )
        .count()
    )

    if knowledge_count == 0 and workflow_count == 0 and tool_assignment_count == 0:
        raise HTTPException(
            status_code=400,
            detail="Employee requires knowledge, workflows, or tool assignments before activation",
        )

    employee.status = "active"
    db.add(employee)
    db.commit()
    db.refresh(employee)

    return {"id": str(employee.id), "status": employee.status}


@app.post("/employees/{employee_id}/pause")
def pause_employee(
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    employee.runtime_state = "paused"
    employee.current_focus = "paused"
    db.add(employee)
    record_safety_event(
        db=db,
        employee=employee,
        org_id=org_id,
        event_type="paused",
        message="Employee paused via API",
        metadata={"initiated_by": auth.get("user_id")},
    )
    db.commit()
    db.refresh(employee)
    return {"employee": serialize_employee(employee)}


@app.post("/employees/{employee_id}/resume")
def resume_employee(
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    if employee.runtime_state == "killed":
        raise HTTPException(status_code=400, detail="EMPLOYEE_KILLED")

    employee.runtime_state = "idle"
    employee.current_focus = None
    db.add(employee)
    record_safety_event(
        db=db,
        employee=employee,
        org_id=org_id,
        event_type="resumed",
        message="Employee resumed via API",
        metadata={"initiated_by": auth.get("user_id")},
    )
    db.commit()
    db.refresh(employee)
    return {"employee": serialize_employee(employee)}


@app.post("/employees/{employee_id}/kill")
def kill_employee(
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    employee.runtime_state = "killed"
    employee.current_focus = "killed"
    db.add(employee)
    record_safety_event(
        db=db,
        employee=employee,
        org_id=org_id,
        event_type="killed",
        message="Employee killed via API",
        metadata={"initiated_by": auth.get("user_id")},
    )
    db.commit()
    db.refresh(employee)
    return {"employee": serialize_employee(employee)}


@app.get("/employees/{employee_id}/tools")
def list_employee_tools(
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    tool_details, tool_ids = get_employee_tool_details(db, employee.id, org_id)

    cached_ids = employee.tools or []
    if sorted(cached_ids) != sorted(tool_ids):
        employee.tools = tool_ids
        db.add(employee)
        db.commit()
        db.refresh(employee)

    return {"employee_id": str(employee.id), "tools": tool_details}


@app.get("/employees/{employee_id}/tool-skills")
def list_employee_tool_skills(
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    assignments = (
        db.query(EmployeeToolAssignment, ToolDefinition)
        .join(ToolDefinition, EmployeeToolAssignment.tool_id == ToolDefinition.id)
        .filter(
            EmployeeToolAssignment.employee_id == employee.id,
            EmployeeToolAssignment.org_id == org_id,
        )
        .order_by(ToolDefinition.name.asc())
        .all()
    )

    if not assignments:
        return {
            "employee_id": str(employee.id),
            "tools": [],
            "policy_notice": "Definition-only: operations listed here require human approval before any run.",
        }

    tool_ids = [assignment.tool_id for assignment, _ in assignments]
    operations = (
        db.query(ToolOperation)
        .filter(ToolOperation.tool_id.in_(tool_ids))
        .all()
    )

    operations_by_tool: Dict[UUID, List[ToolOperation]] = {}
    for operation in operations:
        bucket = operations_by_tool.setdefault(operation.tool_id, [])
        bucket.append(operation)

    for bucket in operations_by_tool.values():
        bucket.sort(key=lambda op: (risk_sort_key(op.risk_level), op.operation_name.lower()))

    skill_map: Dict[UUID, EmployeeToolSkill] = {}
    if operations:
        operation_ids = [operation.id for operation in operations]
        skill_records = (
            db.query(EmployeeToolSkill)
            .filter(
                EmployeeToolSkill.employee_id == employee.id,
                EmployeeToolSkill.tool_operation_id.in_(operation_ids),
            )
            .all()
        )
        skill_map = {record.tool_operation_id: record for record in skill_records}

    tool_payloads: List[Dict[str, Any]] = []
    for assignment, tool in assignments:
        ops = [
            build_operation_skill_entry(operation=operation, skill=skill_map.get(operation.id))
            for operation in operations_by_tool.get(tool.id, [])
        ]
        tool_payloads.append(
            {
                "tool_id": str(tool.id),
                "tool_name": tool.name,
                "description": tool.description,
                "risk_level": tool.risk_level,
                "assigned_at": assignment.assigned_at.isoformat() if assignment.assigned_at else None,
                "operations": ops,
            }
        )

    return {
        "employee_id": str(employee.id),
        "tools": tool_payloads,
        "policy_notice": "Definition-only: enable operations to document approvals; execution still requires runtime gates.",
    }

@app.post("/employees/{employee_id}/suggest-tool")
def suggest_tool(
    payload: ToolSuggestionRequest,
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    description = payload.task_description.strip()
    if not description:
        raise HTTPException(status_code=400, detail="Task description is required")

    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    tool_details, _ = get_employee_tool_details(db, employee.id, org_id)

    if not tool_details:
        return {
            "task": description,
            "suggestions": [],
            "note": "No tools are assigned to this employee yet. Assign tools before requesting suggestions.",
        }

    suggestions = build_tool_suggestions(description, tool_details)
    if not suggestions:
        return {
            "task": description,
            "suggestions": [],
            "note": "Available tools do not match this request. Consider assigning a more appropriate tool.",
        }

    return {
        "task": description,
        "suggestions": suggestions,
        "note": "Recommendations only. Low-risk tools may run in read-only mode; medium-risk tools still require human approval.",
    }



@app.post("/employees/{employee_id}/tools/assign", status_code=status.HTTP_201_CREATED)
def assign_tool_to_employee(
    payload: ToolAssignmentRequest,
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    tool = load_tool(payload.tool_id, db)

    existing = (
        db.query(EmployeeToolAssignment)
        .filter(
            EmployeeToolAssignment.employee_id == employee.id,
            EmployeeToolAssignment.org_id == org_id,
            EmployeeToolAssignment.tool_id == tool.id,
        )
        .first()
    )
    if existing:
        tool_details, tool_ids = get_employee_tool_details(db, employee.id, org_id)
        employee.tools = tool_ids
        db.add(employee)
        db.commit()
        db.refresh(employee)
        return {"employee_id": str(employee.id), "tools": tool_details}

    assignment = EmployeeToolAssignment(
        employee_id=employee.id,
        org_id=org_id,
        tool_id=tool.id,
    )
    db.add(assignment)
    db.flush()

    tool_details, tool_ids = get_employee_tool_details(db, employee.id, org_id)
    employee.tools = tool_ids
    db.add(employee)
    db.commit()
    db.refresh(employee)

    return {"employee_id": str(employee.id), "tools": tool_details}


@app.post("/employees/{employee_id}/tool-skills", status_code=status.HTTP_201_CREATED)
def upsert_employee_tool_skill(
    payload: EmployeeToolSkillRequest,
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    operation = load_tool_operation(payload.tool_operation_id, db)

    assignment = (
        db.query(EmployeeToolAssignment)
        .filter(
            EmployeeToolAssignment.employee_id == employee.id,
            EmployeeToolAssignment.org_id == org_id,
            EmployeeToolAssignment.tool_id == operation.tool_id,
        )
        .first()
    )
    if not assignment:
        raise HTTPException(status_code=400, detail="Tool is not assigned to this employee")

    skill = (
        db.query(EmployeeToolSkill)
        .filter(
            EmployeeToolSkill.employee_id == employee.id,
            EmployeeToolSkill.tool_operation_id == operation.id,
        )
        .first()
    )

    if skill:
        skill.enabled = bool(payload.enabled)
        skill.approval_required_override = payload.approval_required_override
        skill.max_actions_per_day = payload.max_actions_per_day
        skill.notes = payload.notes
        db.add(skill)
    else:
        skill = EmployeeToolSkill(
            employee_id=employee.id,
            org_id=org_id,
            tool_operation_id=operation.id,
            enabled=bool(payload.enabled),
            approval_required_override=payload.approval_required_override,
            max_actions_per_day=payload.max_actions_per_day,
            notes=payload.notes,
        )
        db.add(skill)

    db.commit()
    db.refresh(skill)
    return {
        "employee_id": str(employee.id),
        "tool_id": str(operation.tool_id),
        "operation": build_operation_skill_entry(operation=operation, skill=skill),
    }


@app.get("/employees/{employee_id}/autonomy-policy", response_model=AutonomyPolicyResponse)
def get_autonomy_policy_endpoint(
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AutonomyPolicyResponse:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    policy = ensure_autonomy_policy_record(db, employee.id)
    return AutonomyPolicyResponse(**serialize_autonomy_policy(policy))


@app.post("/employees/{employee_id}/autonomy-policy", response_model=AutonomyPolicyResponse)
def set_autonomy_policy_endpoint(
    payload: AutonomyPolicyRequest,
    employee_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AutonomyPolicyResponse:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    normalized_mode = normalize_autonomy_mode(payload.mode)

    policy = (
        db.query(AutonomyPolicy)
        .filter(AutonomyPolicy.employee_id == employee.id)
        .first()
    )
    if not policy:
        policy = AutonomyPolicy(employee_id=employee.id)
        db.add(policy)

    policy.mode = normalized_mode
    policy.max_actions_per_window = payload.max_actions_per_window
    policy.requires_artifact = bool(payload.requires_artifact)
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return AutonomyPolicyResponse(**serialize_autonomy_policy(policy))


@app.post("/employees/{employee_id}/workflows", status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreateRequest,
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    admin_user = ensure_admin_user(auth, db)
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    name = payload.name.strip()
    description = payload.description.strip()
    if not name or not description:
        raise HTTPException(status_code=400, detail="Workflow name and description are required")

    normalized_status = normalize_workflow_status(payload.status)
    normalized_steps = ensure_valid_workflow_steps(steps=payload.steps, employee=employee, db=db)

    existing = (
        db.query(Workflow)
        .filter(
            Workflow.employee_id == employee.id,
            Workflow.org_id == org_id,
            func.lower(Workflow.name) == name.lower(),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Workflow with this name already exists for the employee")

    workflow = Workflow(
        org_id=org_id,
        employee_id=employee.id,
        name=name,
        description=description,
        steps=normalized_steps,
        status=normalized_status,
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)

    return serialize_workflow(workflow)


@app.get("/employees/{employee_id}/workflows")
def list_employee_workflows(
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    load_employee(employee_id, org_id, db)

    workflows = (
        db.query(Workflow)
        .filter(Workflow.employee_id == employee_id, Workflow.org_id == org_id)
        .order_by(Workflow.created_at.asc())
        .all()
    )
    return [serialize_workflow(item) for item in workflows]


@app.get("/workflows/{workflow_id}")
def get_workflow(
    workflow_id: UUID = Path(..., description="Workflow identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    workflow = load_workflow(workflow_id, org_id, db)
    return serialize_workflow(workflow)


@app.post("/workflows/{workflow_id}/runs", status_code=status.HTTP_201_CREATED)
def launch_workflow_run(
    payload: WorkflowRunLaunchRequest,
    workflow_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    workflow = load_workflow(workflow_id, org_id, db)
    if workflow.status != WORKFLOW_STATUS_ENABLED:
        raise HTTPException(status_code=400, detail="Workflow is disabled")

    employee = load_employee(workflow.employee_id, org_id, db)
    ensure_employee_active(employee)
    ensure_employee_not_blocked(employee, db, org_id)
    enforce_rate_limits(db, employee, org_id)

    metadata = dict(payload.metadata or {})
    if payload.notes:
        metadata["notes"] = [note.strip() for note in payload.notes if note.strip()]

    run = WorkflowRun(
        workflow_id=workflow.id,
        org_id=org_id,
        employee_id=employee.id,
        status=RUN_STATUS_PENDING,
        current_step_index=0,
        run_label=payload.run_name.strip() if payload.run_name and payload.run_name.strip() else None,
        metadata=metadata,
        created_by_user_id=parse_optional_uuid(auth.get("user_id")),
    )
    db.add(run)
    db.flush()

    advance_workflow_run(db=db, run=run, workflow=workflow, employee=employee, org_id=org_id)
    db.refresh(run)

    register_action(db, employee, artifact_created=False)
    db.commit()
    db.refresh(employee)

    logs = (
        db.query(WorkflowRunLog)
        .filter(WorkflowRunLog.workflow_run_id == run.id)
        .order_by(WorkflowRunLog.step_index.asc(), WorkflowRunLog.created_at.asc())
        .all()
    )

    return {
        "run": serialize_workflow_run(run),
        "logs": [serialize_workflow_log(item) for item in logs],
    }


@app.get("/workflow-runs/{run_id}")
def get_workflow_run(
    run_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    run = load_workflow_run(run_id, org_id, db)
    return serialize_workflow_run(run)


@app.get("/workflow-runs/{run_id}/logs")
def list_workflow_run_logs(
    run_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    run = load_workflow_run(run_id, org_id, db)

    logs = (
        db.query(WorkflowRunLog)
        .filter(WorkflowRunLog.workflow_run_id == run.id)
        .order_by(WorkflowRunLog.step_index.asc(), WorkflowRunLog.created_at.asc())
        .all()
    )
    return [serialize_workflow_log(item) for item in logs]


@app.post("/workflow-runs/{run_id}/resume")
def resume_workflow_run(
    payload: WorkflowRunResumeRequest,
    run_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    run = load_workflow_run(run_id, org_id, db)
    if run.status != RUN_STATUS_PAUSED:
        raise HTTPException(status_code=400, detail="Workflow run is not paused")

    workflow = load_workflow(run.workflow_id, org_id, db)
    employee = load_employee(run.employee_id, org_id, db)
    ensure_employee_not_blocked(employee, db, org_id)
    enforce_rate_limits(db, employee, org_id)

    log_entry = None
    if run.active_log_id:
        log_entry = (
            db.query(WorkflowRunLog)
            .filter(WorkflowRunLog.id == run.active_log_id)
            .first()
        )
    if not log_entry:
        raise HTTPException(status_code=400, detail="No active step to resume")

    if run.waiting_reason == "awaiting_human_response":
        response_text = payload.response.strip()
        if not response_text:
            raise HTTPException(status_code=400, detail="Response is required to proceed")
        handle_waiting_ask_response(
            run=run,
            log_entry=log_entry,
            response_text=response_text,
            metadata=payload.metadata,
        )
        db.add(log_entry)
        db.add(run)
        db.commit()

    elif run.waiting_reason == "awaiting_tool_approval":
        if not run.pending_approval_id:
            raise HTTPException(status_code=400, detail="Missing approval reference")
        approval = load_tool_approval_request(run.pending_approval_id, org_id, db)

        _finalize_tool_after_approval(
            db=db,
            run=run,
            workflow=workflow,
            approval=approval,
            log_entry=log_entry,
        )
        db.add(log_entry)
        db.add(run)
        db.commit()

    elif run.waiting_reason == "tool_execution_error":
        raise HTTPException(status_code=409, detail=run.last_error or "Tool execution error requires manual resolution")

    else:
        raise HTTPException(status_code=400, detail="Workflow run is paused for an unsupported reason")

    advance_workflow_run(db=db, run=run, workflow=workflow, employee=employee, org_id=org_id)
    db.refresh(run)

    register_action(db, employee, artifact_created=False)
    db.commit()
    db.refresh(employee)

    logs = (
        db.query(WorkflowRunLog)
        .filter(WorkflowRunLog.workflow_run_id == run.id)
        .order_by(WorkflowRunLog.step_index.asc(), WorkflowRunLog.created_at.asc())
        .all()
    )

    return {
        "run": serialize_workflow_run(run),
        "logs": [serialize_workflow_log(item) for item in logs],
    }


@app.get("/employees/{employee_id}/tool-executions")
def list_employee_tool_executions(
    employee_id: UUID = Path(..., description="Employee identifier"),
    status_filter: Optional[str] = None,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    query = (
        db.query(ToolExecutionLog)
        .filter(
            ToolExecutionLog.employee_id == employee.id,
            ToolExecutionLog.org_id == org_id,
        )
        .order_by(ToolExecutionLog.created_at.desc())
    )

    if status_filter and status_filter.strip():
        query = query.filter(ToolExecutionLog.status == status_filter.strip().lower())

    logs = query.limit(100).all()

    return {
        "employee_id": str(employee.id),
        "logs": [serialize_tool_execution_log(log_entry) for log_entry in logs],
    }


@app.get("/tool-approvals")
def list_tool_approvals(
    status_filter: Optional[str] = None,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    workspace_scope = current_workspace_id(auth)
    query = (
        db.query(ToolApprovalRequest)
        .filter(ToolApprovalRequest.org_id == org_id)
        .order_by(ToolApprovalRequest.requested_at.desc())
    )

    if workspace_scope:
        query = query.join(AIEmployee, ToolApprovalRequest.employee_id == AIEmployee.id).filter(AIEmployee.workspace_id == workspace_scope)

    if status_filter and status_filter.strip():
        query = query.filter(ToolApprovalRequest.status == status_filter.strip().lower())

    approvals = query.limit(100).all()
    return [serialize_tool_approval(approval) for approval in approvals]


@app.post("/tool-approvals/{approval_id}/decision")
def decide_tool_approval(
    payload: ToolApprovalDecisionRequest,
    approval_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    ensure_tool_execution_allowed()

    org_id = UUID(auth["org_id"])
    user_id = UUID(auth["user_id"])

    approval = load_tool_approval_request(approval_id, org_id, db)

    if approval.status != "pending":
        raise HTTPException(status_code=400, detail="Approval request is already decided")

    approver = (
        db.query(User)
        .filter(User.id == user_id, User.org_id == org_id)
        .first()
    )
    if not approver:
        raise HTTPException(status_code=403, detail="User is not authorized to decide approvals")

    employee = load_employee(approval.employee_id, org_id, db)
    tool = load_tool(approval.tool_id, db)

    _, assigned_tool_ids = get_employee_tool_details(db, employee.id, org_id)
    if str(tool.id) not in assigned_tool_ids:
        raise HTTPException(status_code=403, detail="Tool is not assigned to this employee")

    ensure_operation_allowed(tool, approval.operation)

    decision_notes = (payload.notes or "").strip()
    approver_email = approver.email
    decision_timestamp = datetime.utcnow()

    approval.decided_at = decision_timestamp
    approval.decided_by = approver.id

    parameters = approval.parameters or {}
    pending_log = (
        db.query(ToolExecutionLog)
        .filter(
            ToolExecutionLog.approval_request_id == approval.id,
            ToolExecutionLog.org_id == org_id,
        )
        .order_by(ToolExecutionLog.created_at.desc())
        .first()
    )

    decision_metadata: Dict[str, Any] = {
        "decision": payload.decision,
        "decided_by": approver_email,
        "decided_at": decision_timestamp.isoformat(),
    }
    if decision_notes:
        decision_metadata["notes"] = decision_notes

    if payload.decision == "reject":
        approval.status = "rejected"
        decision_metadata["decision"] = "rejected"

        rejection_explanation = "Understood. I will not proceed. Would you like an alternative?"
        if pending_log:
            pending_log.status = "rejected"
            pending_log.result_summary = rejection_explanation
            pending_log.result_payload = decision_metadata

        log_entry = record_tool_execution(
            db,
            employee=employee,
            tool=tool,
            operation=approval.operation,
            status="rejected",
            parameters=parameters,
            summary=rejection_explanation,
            result_payload=decision_metadata,
            approval_request=approval,
        )

        db.refresh(approval)
        return {
            "status": "rejected",
            "explanation": rejection_explanation,
            "log_id": str(log_entry.id),
            "approval": serialize_tool_approval(approval),
        }

    approval.status = "approved"
    decision_metadata["decision"] = "approved"

    if pending_log:
        pending_log.status = "approved"
        pending_log.result_summary = decision_notes or f"Approved by {approver_email}."
        pending_log.result_payload = decision_metadata

    execution_service = get_tool_execution_service()

    try:
        result_payload, execution_summary = execution_service.execute(
            tool=tool,
            operation=approval.operation,
            parameters=parameters,
            db=db,
            employee=employee,
        )
    except ToolExecutionError as exc:
        failure_message = f"Execution failed after approval: {exc}"
        decision_metadata["error"] = str(exc)
        if pending_log:
            pending_log.status = "failed"
            pending_log.result_summary = failure_message
            pending_log.result_payload = decision_metadata

        log_entry = record_tool_execution(
            db,
            employee=employee,
            tool=tool,
            operation=approval.operation,
            status="failed",
            parameters=parameters,
            summary=failure_message,
            result_payload=decision_metadata,
            approval_request=approval,
        )
        db.refresh(approval)
        raise HTTPException(
            status_code=500,
            detail={
                "message": failure_message,
                "log_id": str(log_entry.id),
            },
        ) from exc

    final_summary = (
        f"{execution_summary} (Approved by {approver_email} at {decision_timestamp.isoformat()}.)"
    )
    explanation = (
        f"I ran {tool.name} using the {approval.operation} operation after your approval. "
        f"{execution_summary} Let me know if you need anything else."
    )

    execution_log_payload = {
        "decision": decision_metadata,
        "tool_result": result_payload,
    }

    log_entry = record_tool_execution(
        db,
        employee=employee,
        tool=tool,
        operation=approval.operation,
        status="completed",
        parameters=parameters,
        summary=final_summary,
        result_payload=execution_log_payload,
        approval_request=approval,
    )

    db.refresh(approval)

    return {
        "status": "approved",
        "summary": execution_summary,
        "result": result_payload,
        "explanation": explanation,
        "log_id": str(log_entry.id),
        "approval": serialize_tool_approval(approval),
    }


@app.post("/approvals/{approval_id}")
def decide_tool_approval_alias(
    payload: ApprovalDecisionRequest,
    approval_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    service = ApprovalService(db)
    approval = db.query(ToolApprovalRequest).filter(ToolApprovalRequest.id == approval_id).first()
    if approval is None:
        raise HTTPException(status_code=404, detail="Approval request not found")
    workspace_id = approval.workspace_id
    if workspace_id is None:
        employee = db.query(AIEmployee).filter(AIEmployee.id == approval.employee_id).first()
        if employee is None or employee.workspace_id is None:
            raise HTTPException(status_code=400, detail="Approval request is missing workspace context")
        workspace_id = employee.workspace_id

    normalized = "approved" if payload.decision == "approve" else "rejected"
    result = service.decide_approval(
        auth=auth,
        workspace_id=workspace_id,
        approval_id=approval_id,
        decision=normalized,
        notes=payload.notes,
    )
    return {
        "status": payload.decision,
        "result": result,
    }


@app.post("/executions/{execution_id}/retry")
def retry_tool_execution(
    execution_id: UUID,
    payload: ExecutionRetryRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    service = ApprovalService(db)
    return service.retry_execution(
        auth=auth,
        execution_id=execution_id,
        reason=payload.reason,
    )


@app.post("/employees/{employee_id}/tools/{tool_id}/execute")
def execute_employee_tool(
    payload: ToolExecutionRequest,
    employee_id: UUID,
    tool_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    ensure_tool_execution_allowed()

    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    ensure_employee_not_blocked(employee, db, org_id)
    enforce_rate_limits(db, employee, org_id)
    tool = load_tool(tool_id, db)

    tool_details, tool_ids = get_employee_tool_details(db, employee.id, org_id)
    if str(tool.id) not in tool_ids:
        raise HTTPException(status_code=403, detail="Tool is not assigned to this employee")

    cached_ids = employee.tools or []
    if sorted(cached_ids) != sorted(tool_ids):
        employee.tools = tool_ids
        db.add(employee)
        db.commit()
        db.refresh(employee)

    operation = payload.operation.strip()
    if not operation:
        raise HTTPException(status_code=400, detail="Operation is required")

    ensure_operation_allowed(tool, operation)

    parameters = payload.parameters or {}
    justification = (payload.justification or "").strip()

    execution_service = get_tool_execution_service()
    risk_level = normalize_risk_level(tool.risk_level)

    if risk_level == "high":
        summary = "Execution blocked: high-risk tools are disabled until approvals are in place."
        record_tool_execution(
            db,
            employee=employee,
            tool=tool,
            operation=operation,
            status="blocked_high_risk",
            parameters=parameters,
            summary=summary,
        )
        raise HTTPException(status_code=403, detail=summary)

    if risk_level == "medium" or tool.approval_required:
        if not justification:
            justification = (
                f"{tool.name} requires human approval before running the {operation} operation."
            )

        approval_risk_level = "medium"
        approval_request = ToolApprovalRequest(
            employee_id=employee.id,
            org_id=employee.org_id,
            tool_id=tool.id,
            tool_name=tool.name,
            operation=operation,
            action_description=justification,
            risk_level=approval_risk_level,
            parameters=parameters,
            status="pending",
        )
        db.add(approval_request)
        db.commit()
        db.refresh(approval_request)

        summary = (
            f"Approval requested for {tool.name} ({operation}). Awaiting human confirmation."
        )
        log_entry = record_tool_execution(
            db,
            employee=employee,
            tool=tool,
            operation=operation,
            status="pending_approval",
            parameters=parameters,
            summary=summary,
            approval_request=approval_request,
        )

        register_action(db, employee, artifact_created=False)
        db.commit()
        db.refresh(employee)

        return {
            "status": "pending_approval",
            "approval_request_id": str(approval_request.id),
            "summary": summary,
              "explanation": (
                  f"I requested human approval to run {tool.name} using the {operation} operation. "
                  "I'm waiting for approval to proceed."
              ),
            "log_id": str(log_entry.id),
        }

    try:
        result_payload, summary = execution_service.execute(
            tool=tool,
            operation=operation,
            parameters=parameters,
            db=db,
            employee=employee,
        )
    except ToolExecutionError as exc:
        error_message = str(exc)
        record_tool_execution(
            db,
            employee=employee,
            tool=tool,
            operation=operation,
            status="failed",
            parameters=parameters,
            summary=error_message,
        )
        raise HTTPException(status_code=400, detail=error_message)

    explanation = (
        f"I ran {tool.name} using the {operation} operation in read-only mode. "
        f"{summary} Let me know if you would like me to explore follow-up analysis or prepare a report."
    )

    log_entry = record_tool_execution(
        db,
        employee=employee,
        tool=tool,
        operation=operation,
        status="completed",
        parameters=parameters,
        summary=summary,
        result_payload=result_payload,
    )

    register_action(db, employee, artifact_created=False)
    db.commit()
    db.refresh(employee)

    return {
        "status": "completed",
        "summary": summary,
        "result": result_payload,
        "explanation": explanation,
        "log_id": str(log_entry.id),
    }


@app.post("/employees/{employee_id}/knowledge", status_code=status.HTTP_201_CREATED)
def attach_knowledge_source_to_employee(
    payload: KnowledgeAttachmentRequest,
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    source = load_knowledge_source(payload.knowledge_source_id, org_id, db)
    knowledge_type = resolve_entry_type_for_source(source.type)
    priority = normalize_priority(payload.priority)

    metadata = {
        "source_uri": source.source_uri,
        "version": source.version,
        "attached_via": "registry",
        "attached_at": datetime.utcnow().isoformat(),
    }

    entry = store_knowledge(
        db=db,
        employee=employee,
        knowledge_type=knowledge_type,
        title=derive_title(source.source_uri, None),
        raw_content="",
        metadata=metadata,
        knowledge_source_id=source.id,
        priority=priority,
    )

    db.commit()
    db.refresh(entry)
    return serialize_knowledge(entry, source)


@app.post("/employees/{employee_id}/knowledge/pdf", status_code=status.HTTP_201_CREATED)
def upload_pdf_knowledge(
    employee_id: UUID = Path(..., description="Employee identifier"),
    file: UploadFile = File(...),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    raw_text, page_count = extract_pdf_text(file)
    metadata = {
        "filename": file.filename,
        "pages": page_count,
        "uploaded_at": datetime.utcnow().isoformat(),
    }

    title = derive_title(filename_to_title(file.filename), None)
    try:
        source_uri = file.filename or f"upload://{employee.id}/{uuid.uuid4()}"
        source = register_knowledge_source(
            db=db,
            org_id=employee.org_id,
            source_type="pdf",
            source_uri=source_uri,
            version=metadata.get("uploaded_at"),
        )
        entry = store_knowledge(
            db=db,
            employee=employee,
            knowledge_type=DOCUMENT_KNOWLEDGE_TYPE,
            title=title,
            raw_content=raw_text,
            metadata=metadata,
            knowledge_source_id=source.id,
        )
        index_knowledge_entry(db=db, embedding_service=get_embedding_service(), entry=entry)
        db.commit()
    except Exception as exc:  # pragma: no cover - defensive rollback
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to store knowledge entry") from exc

    db.refresh(entry)
    return serialize_knowledge(entry, source)


@app.post("/employees/{employee_id}/knowledge/guided", status_code=status.HTTP_201_CREATED)
def guided_onboarding_knowledge(
    payload: GuidedOnboardingRequest,
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    content = build_guided_text(payload)
    metadata = {
        "responsibilities": payload.responsibilities.strip(),
        "boundaries": payload.boundaries.strip(),
        "preferred_tools": payload.preferred_tools.strip(),
        "risk_tolerance": payload.risk_tolerance.strip(),
        "recorded_at": datetime.utcnow().isoformat(),
    }

    title = derive_title("Guided onboarding", payload.title)
    try:
        source = register_knowledge_source(
            db=db,
            org_id=employee.org_id,
            source_type=resolve_source_type_for_entry(GUIDED_KNOWLEDGE_TYPE),
            source_uri=f"guided://{employee.id}/{uuid.uuid4()}",
            version=metadata.get("recorded_at"),
        )
        entry = store_knowledge(
            db=db,
            employee=employee,
            knowledge_type=GUIDED_KNOWLEDGE_TYPE,
            title=title,
            raw_content=content,
            metadata=metadata,
            knowledge_source_id=source.id,
        )
        index_knowledge_entry(db=db, embedding_service=get_embedding_service(), entry=entry)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to store knowledge entry") from exc

    db.refresh(entry)
    return serialize_knowledge(entry, source)


@app.post("/employees/{employee_id}/knowledge/interview", status_code=status.HTTP_201_CREATED)
def interview_knowledge(
    payload: InterviewKnowledgeRequest,
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    summary_text = (payload.summary or payload.transcript).strip()
    if not summary_text:
        raise HTTPException(status_code=400, detail="Summary or transcript content is required")

    metadata = {
        "transcript_length": len(payload.transcript.strip()),
        "summary_provided": bool(payload.summary and payload.summary.strip()),
        "recorded_at": datetime.utcnow().isoformat(),
    }

    title = derive_title("Interview summary", payload.title)
    try:
        source = register_knowledge_source(
            db=db,
            org_id=employee.org_id,
            source_type=resolve_source_type_for_entry(INTERVIEW_KNOWLEDGE_TYPE),
            source_uri=f"interview://{employee.id}/{uuid.uuid4()}",
            version=metadata.get("recorded_at"),
        )
        entry = store_knowledge(
            db=db,
            employee=employee,
            knowledge_type=INTERVIEW_KNOWLEDGE_TYPE,
            title=title,
            raw_content=summary_text,
            metadata=metadata,
            knowledge_source_id=source.id,
        )
        index_knowledge_entry(db=db, embedding_service=get_embedding_service(), entry=entry)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to store knowledge entry") from exc

    db.refresh(entry)
    return serialize_knowledge(entry, source)


@app.post("/employees/{employee_id}/knowledge/template", status_code=status.HTTP_201_CREATED)
def template_knowledge(
    payload: TemplateKnowledgeRequest,
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    template_text = build_template_text(employee.role)
    metadata = {
        "template_role": employee.role,
        "applied_at": datetime.utcnow().isoformat(),
        "source": "system_default",
    }

    title = derive_title(f"Template - {employee.role}", payload.title)
    try:
        source = register_knowledge_source(
            db=db,
            org_id=employee.org_id,
            source_type=resolve_source_type_for_entry(TEMPLATE_KNOWLEDGE_TYPE),
            source_uri=f"template://{employee.id}/{uuid.uuid4()}",
            version=metadata.get("applied_at"),
        )
        entry = store_knowledge(
            db=db,
            employee=employee,
            knowledge_type=TEMPLATE_KNOWLEDGE_TYPE,
            title=title,
            raw_content=template_text,
            metadata=metadata,
            knowledge_source_id=source.id,
        )
        index_knowledge_entry(db=db, embedding_service=get_embedding_service(), entry=entry)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to store knowledge entry") from exc

    db.refresh(entry)
    return serialize_knowledge(entry)


@app.get("/employees/{employee_id}/knowledge")
def list_employee_knowledge(
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    entries = (
        db.query(EmployeeKnowledge)
        .filter(EmployeeKnowledge.employee_id == employee.id)
        .order_by(EmployeeKnowledge.priority.desc(), EmployeeKnowledge.created_at.asc())
        .all()
    )
    source_ids = {entry.knowledge_source_id for entry in entries if entry.knowledge_source_id}
    source_map: Dict[UUID, KnowledgeSource] = {}
    if source_ids:
        sources = (
            db.query(KnowledgeSource)
            .filter(KnowledgeSource.id.in_(source_ids), KnowledgeSource.org_id == org_id)
            .all()
        )
        source_map = {source.id: source for source in sources}

    return [
        serialize_knowledge(entry, source_map.get(entry.knowledge_source_id))
        for entry in entries
    ]


@app.delete("/employees/{employee_id}/knowledge/{knowledge_id}")
def remove_employee_knowledge(
    employee_id: UUID = Path(..., description="Employee identifier"),
    knowledge_id: UUID = Path(..., description="Knowledge entry identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    entry = (
        db.query(EmployeeKnowledge)
        .filter(
            EmployeeKnowledge.id == knowledge_id,
            EmployeeKnowledge.employee_id == employee.id,
            EmployeeKnowledge.org_id == org_id,
        )
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Knowledge entry not found")

    db.query(EmployeeKnowledgeChunk).filter(EmployeeKnowledgeChunk.knowledge_id == entry.id).delete(synchronize_session=False)
    db.delete(entry)
    db.commit()
    return {"status": "removed", "knowledge_id": str(knowledge_id)}


@app.post("/config/rag/enable")
def enable_rag_feature(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    admin_user = ensure_admin_user(auth, db)
    set_rag_enabled(True)
    return {"rag_enabled": True, "updated_by": str(admin_user.id)}


@app.post("/config/rag/disable")
def disable_rag_feature(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    admin_user = ensure_admin_user(auth, db)
    set_rag_enabled(False)
    return {"rag_enabled": False, "updated_by": str(admin_user.id)}


@app.post("/employees/{employee_id}/think")
def employee_think(
    payload: ThinkRequest,
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is required")

    ensure_rag_enabled()

    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)

    task: Optional[Task] = None
    if payload.task_id:
        task = load_task_for_org(payload.task_id, org_id, db)
        if task.employee_id != employee.id:
            raise HTTPException(status_code=403, detail="Task does not belong to this employee")

    workflow_run: Optional[WorkflowRun] = None
    if payload.workflow_run_id:
        workflow_run = load_workflow_run(payload.workflow_run_id, org_id, db)
        if workflow_run.employee_id != employee.id:
            raise HTTPException(status_code=403, detail="Workflow run does not belong to this employee")

    embedding_service = get_embedding_service()
    ensure_employee_knowledge_indexed(db, embedding_service, employee)

    retrieved = retrieve_knowledge(
        db=db,
        embedding_service=embedding_service,
        employee_id=employee.id,
        org_id=org_id,
        query=question,
        limit=max(1, min(payload.limit, 10)),
    )
    references = build_reference_entries(retrieved or [], limit=payload.limit)

    employee_instructions = ""
    if isinstance(employee.permissions, dict):
        employee_instructions = (employee.permissions.get("instructions") or "").strip()

    reasoning_service = get_reasoning_service()
    answer = reasoning_service.generate_employee_response(
        employee_name=employee.name or "AI Employee",
        role=employee.role,
        instructions=employee_instructions,
        command=question,
        retrieved_context=retrieved or [],
    )

    log_metadata = record_reference_usage(
        db=db,
        org_id=org_id,
        employee=employee,
        query=question,
        references=references,
        initiated_by_user_id=parse_optional_uuid(auth.get("user_id")),
        task=task,
        workflow_run=workflow_run,
    )

    response: Dict[str, Any] = {
        "answer": answer,
        "reference_used": references,
        "note": "Grounded response generated from retrieved company knowledge.",
        "rag_enabled": is_rag_enabled(),
    }
    if task:
        response["task_id"] = str(task.id)
    if workflow_run:
        response["workflow_run_id"] = str(workflow_run.id)
    if log_metadata.get("reference_log_id"):
        response["reference_log_id"] = log_metadata["reference_log_id"]
    if log_metadata.get("workflow_run_log_id"):
        response["workflow_run_log_id"] = log_metadata["workflow_run_log_id"]

    if not references:
        response["reference_used"] = []
        response["note"] = "No references found. Response was generated without retrieved company context."

    return response


@app.post("/employees/{employee_id}/voice/transcripts")
def transcribe_employee_voice(
    employee_id: UUID = Path(..., description="Employee identifier"),
    audio: UploadFile = File(...),
    metadata: Optional[str] = Form(None),
    session_id: Optional[str] = Form(None),
    task_id: Optional[str] = Form(None),
    workflow_run_id: Optional[str] = Form(None),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    user_id = UUID(auth["user_id"])
    employee = load_employee(employee_id, org_id, db)

    voice_metadata = parse_voice_metadata(metadata)
    ensure_voice_intent_allowed(voice_metadata)

    derived_session_id = session_id or voice_metadata.get("session_id")
    if derived_session_id is not None and not isinstance(derived_session_id, str):
        derived_session_id = str(derived_session_id)

    resolved_task_id = parse_uuid_field(task_id, "task_id")
    if not resolved_task_id and voice_metadata.get("task_id"):
        resolved_task_id = parse_uuid_field(str(voice_metadata["task_id"]), "task_id")

    resolved_workflow_run_id = parse_uuid_field(workflow_run_id, "workflow_run_id")
    if not resolved_workflow_run_id and voice_metadata.get("workflow_run_id"):
        resolved_workflow_run_id = parse_uuid_field(str(voice_metadata["workflow_run_id"]), "workflow_run_id")

    audio_mime = (audio.content_type or "audio/wav").lower()
    if audio_mime not in VOICE_ALLOWED_AUDIO_MIME_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported audio content type")

    audio_bytes = audio.file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is empty")

    speech_service = get_speech_service()
    transcription = speech_service.transcribe(audio_bytes=audio_bytes, mime_type=audio_mime)
    transcript_text = transcription.text.strip()

    log_metadata = {**voice_metadata}
    log_metadata.update(
        {
            "audio_filename": audio.filename,
            "audio_mime_type": audio_mime,
            "transcription_confidence": transcription.confidence,
            "channel": "voice",
            "direction": "input",
        }
    )

    log_entry = log_voice_interaction(
        db=db,
        org_id=org_id,
        employee_id=employee.id,
        initiated_by_user_id=user_id,
        interaction_type="transcription",
        metadata=log_metadata,
        input_transcript=transcript_text,
        task_id=resolved_task_id,
        workflow_run_id=resolved_workflow_run_id,
        session_id=derived_session_id if derived_session_id else None,
        status="completed",
    )

    return {
        "transcript": transcript_text,
        "confidence": transcription.confidence,
        "log_id": str(log_entry.id),
        "session_id": str(log_entry.session_id),
        "metadata": log_entry.metadata_store or {},
        "status": log_entry.status,
    }


@app.post("/employees/{employee_id}/voice/speech")
def synthesize_employee_voice(
    payload: VoiceSynthesisRequest,
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    user_id = UUID(auth["user_id"])
    employee = load_employee(employee_id, org_id, db)

    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is required for speech synthesis")

    metadata = payload.metadata or {}
    ensure_voice_intent_allowed(metadata)

    derived_session_id = payload.session_id or metadata.get("session_id")
    if derived_session_id is not None and not isinstance(derived_session_id, str):
        derived_session_id = str(derived_session_id)

    resolved_task_id = parse_uuid_field(payload.task_id, "task_id")
    if not resolved_task_id and metadata.get("task_id"):
        resolved_task_id = parse_uuid_field(str(metadata["task_id"]), "task_id")

    resolved_workflow_run_id = parse_uuid_field(payload.workflow_run_id, "workflow_run_id")
    if not resolved_workflow_run_id and metadata.get("workflow_run_id"):
        resolved_workflow_run_id = parse_uuid_field(str(metadata["workflow_run_id"]), "workflow_run_id")

    speech_service = get_speech_service()
    synthesis = speech_service.synthesize(text=text, voice=payload.voice)

    audio_data_uri = synthesis.audio_b64
    if not audio_data_uri.startswith("data:"):
        audio_data_uri = f"data:{synthesis.mime_type};base64,{synthesis.audio_b64}"

    log_metadata = {**metadata}
    log_metadata.update(
        {
            "voice": payload.voice,
            "audio_mime_type": synthesis.mime_type,
            "generated_audio_length": len(synthesis.audio_b64),
            "channel": "voice",
            "direction": "output",
        }
    )

    log_entry = log_voice_interaction(
        db=db,
        org_id=org_id,
        employee_id=employee.id,
        initiated_by_user_id=user_id,
        interaction_type="synthesis",
        metadata=log_metadata,
        input_transcript=text,
        output_transcript=text,
        output_audio=synthesis,
        task_id=resolved_task_id,
        workflow_run_id=resolved_workflow_run_id,
        session_id=derived_session_id if derived_session_id else None,
        status="completed",
    )

    return {
        "audio": audio_data_uri,
        "mime_type": synthesis.mime_type,
        "log_id": str(log_entry.id),
        "session_id": str(log_entry.session_id),
        "metadata": log_entry.metadata_store or {},
        "status": log_entry.status,
    }


@app.post("/meetings", status_code=status.HTTP_201_CREATED)
def create_meeting_record(
    payload: MeetingCreateRequest,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    user_id = UUID(auth["user_id"])

    employee = load_employee(payload.employee_id, org_id, db)
    ensure_employee_active(employee)

    metadata = payload.metadata or {}
    if not isinstance(metadata, dict):
        raise HTTPException(status_code=400, detail="metadata must be an object")

    meeting = Meeting(
        org_id=org_id,
        employee_id=employee.id,
        title=payload.title.strip(),
        scheduled_for=payload.scheduled_for,
        participants=normalize_participants(payload.participants),
        agenda=(payload.agenda or "").strip() or None,
        metadata_store=metadata,
        created_by_user_id=user_id,
        updated_by_user_id=user_id,
    )

    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    record_meeting_log(
        db=db,
        meeting=meeting,
        initiated_by_user_id=user_id,
        event_type="created",
        payload={
            "title": meeting.title,
            "participants": meeting.participants,
        },
    )

    return serialize_meeting(meeting)


@app.get("/meetings")
def list_meetings(
    employee_id: Optional[str] = None,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    workspace_scope = current_workspace_id(auth)
    query = db.query(Meeting).filter(Meeting.org_id == org_id)

    if workspace_scope:
        query = query.join(AIEmployee, Meeting.employee_id == AIEmployee.id).filter(AIEmployee.workspace_id == workspace_scope)

    if employee_id:
        employee_uuid = parse_uuid_field(employee_id, "employee_id")
        load_employee(employee_uuid, org_id, db)
        query = query.filter(Meeting.employee_id == employee_uuid)

    meetings = query.order_by(Meeting.created_at.desc()).limit(100).all()
    return [serialize_meeting(meeting) for meeting in meetings]


@app.get("/meetings/{meeting_id}")
def get_meeting_detail(
    meeting_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    meeting = load_meeting(meeting_id, org_id, db)
    drafts = get_meeting_drafts(db, meeting)

    logs = (
        db.query(MeetingLog)
        .filter(MeetingLog.meeting_id == meeting.id)
        .order_by(MeetingLog.created_at.desc())
        .limit(50)
        .all()
    )

    return {
        "meeting": serialize_meeting(meeting, drafts=drafts),
        "logs": [serialize_meeting_log(log) for log in logs],
    }


@app.patch("/meetings/{meeting_id}")
def update_meeting_record(
    payload: MeetingUpdateRequest,
    meeting_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    user_id = UUID(auth["user_id"])
    meeting = load_meeting(meeting_id, org_id, db)

    if payload.title is not None:
        meeting.title = payload.title.strip() or meeting.title
    if payload.scheduled_for is not None:
        meeting.scheduled_for = payload.scheduled_for
    if payload.participants is not None:
        meeting.participants = normalize_participants(payload.participants)
    if payload.agenda is not None:
        meeting.agenda = payload.agenda.strip() or None
    if payload.metadata is not None:
        if not isinstance(payload.metadata, dict):
            raise HTTPException(status_code=400, detail="metadata must be an object")
        existing = meeting.metadata_store or {}
        existing.update(payload.metadata)
        meeting.metadata_store = existing

    meeting.updated_by_user_id = user_id
    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    record_meeting_log(
        db=db,
        meeting=meeting,
        initiated_by_user_id=user_id,
        event_type="updated",
        payload={
            "title": meeting.title,
            "scheduled_for": meeting.scheduled_for.isoformat() if meeting.scheduled_for else None,
        },
    )

    drafts = get_meeting_drafts(db, meeting)
    return serialize_meeting(meeting, drafts=drafts)


@app.post("/meetings/{meeting_id}/prepare")
def prepare_for_meeting(
    payload: MeetingPrepRequest,
    meeting_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    user_id = UUID(auth["user_id"])
    meeting = load_meeting(meeting_id, org_id, db)
    employee = load_employee(meeting.employee_id, org_id, db)

    guidance = generate_meeting_prep_guidance(
        meeting=meeting,
        employee=employee,
        org_id=org_id,
        db=db,
        focus_questions=payload.focus_questions,
        additional_context=payload.additional_context,
    )

    log_entry = record_meeting_log(
        db=db,
        meeting=meeting,
        initiated_by_user_id=user_id,
        event_type="prep_generated",
        payload={
            "focus_questions": payload.focus_questions,
        },
    )

    return {
        "advice": guidance["structured"],
        "raw_output": guidance["raw_output"],
        "sources": guidance["sources"],
        "log_id": str(log_entry.id),
    }


@app.post("/demo/day13-seed")
def demo_day13_seed(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    employee = (
        db.query(AIEmployee)
        .filter(AIEmployee.org_id == org_id)
        .order_by(AIEmployee.created_at.asc())
        .first()
    )
    if not employee:
        raise HTTPException(status_code=400, detail="No employee found to seed demo")

    workflow = Workflow(
        org_id=org_id,
        employee_id=employee.id,
        name="Day13 Demo Workflow",
        description="Minimal workflow for Day 13 demo",
        steps=[],
        status=WORKFLOW_STATUS_ENABLED,
    )
    db.add(workflow)
    db.flush()

    tasks_created = []
    for t_type in ["missing_info", "approval_needed", "tool_failure"]:
        task = Task(
            workspace_id=employee.workspace_id,
            employee_id=employee.id,
            workflow_id=workflow.id,
            title=f"demo_{t_type}",
            description=f"Demo task for {t_type}",
            status="pending",
            priority="medium",
            task_type=t_type,
        )
        db.add(task)
        db.flush()
        tasks_created.append(task)

    trigger = Trigger(
        org_id=org_id,
        employee_id=employee.id,
        type="manual_demo",
        condition="demo",
        task_id=tasks_created[0].id,
        enabled=True,
        metadata_store={"demo": True},
    )
    db.add(trigger)
    db.commit()
    db.refresh(workflow)
    db.refresh(trigger)

    return {
        "workflow_id": str(workflow.id),
        "task_ids": [str(t.id) for t in tasks_created],
        "trigger_id": str(trigger.id),
    }


@app.post("/meetings/{meeting_id}/notes")
def record_meeting_notes(
    payload: MeetingNotesRequest,
    meeting_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    notes_text = payload.notes.strip()
    if not notes_text:
        raise HTTPException(status_code=400, detail="notes are required")

    org_id = UUID(auth["org_id"])
    user_id = UUID(auth["user_id"])
    meeting = load_meeting(meeting_id, org_id, db)

    structured = update_meeting_notes_record(
        db=db,
        meeting=meeting,
        user_id=user_id,
        additional_notes=notes_text,
        source_label=payload.source_label or "manual_entry",
        metadata=payload.metadata,
        mark_as_transcript=False,
    )

    log_entry = record_meeting_log(
        db=db,
        meeting=meeting,
        initiated_by_user_id=user_id,
        event_type="notes_recorded",
        payload={
            "source": payload.source_label or "manual_entry",
            "length": len(notes_text),
        },
    )

    return {
        "structured_notes": structured,
        "log_id": str(log_entry.id),
    }


@app.post("/meetings/{meeting_id}/notes/transcript")
def upload_meeting_transcript(
    meeting_id: UUID,
    file: UploadFile = File(...),
    metadata: Optional[str] = Form(None),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    user_id = UUID(auth["user_id"])
    meeting = load_meeting(meeting_id, org_id, db)

    transcript_bytes = file.file.read()
    if not transcript_bytes:
        raise HTTPException(status_code=400, detail="Transcript file is empty")

    try:
        transcript_text = transcript_bytes.decode("utf-8")
    except Exception:
        transcript_text = transcript_bytes.decode("latin-1", errors="ignore")

    metadata_payload = {}
    if metadata:
        metadata_payload = parse_voice_metadata(metadata)

    structured = update_meeting_notes_record(
        db=db,
        meeting=meeting,
        user_id=user_id,
        additional_notes=transcript_text,
        source_label=file.filename or "transcript_upload",
        metadata=metadata_payload,
        mark_as_transcript=True,
    )

    log_entry = record_meeting_log(
        db=db,
        meeting=meeting,
        initiated_by_user_id=user_id,
        event_type="transcript_uploaded",
        payload={
            "filename": file.filename,
            "length": len(transcript_text),
        },
    )

    return {
        "structured_notes": structured,
        "log_id": str(log_entry.id),
    }


@app.post("/meetings/{meeting_id}/summarize")
def summarize_meeting(
    payload: MeetingSummarizeRequest,
    meeting_id: UUID,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    user_id = UUID(auth["user_id"])
    meeting = load_meeting(meeting_id, org_id, db)
    employee = load_employee(meeting.employee_id, org_id, db)

    reasoning_service = get_reasoning_service()
    outputs = generate_summary_and_actions(meeting=meeting, reasoning_service=reasoning_service)

    meeting.summary = outputs["summary"]
    meeting.action_items = _merge_action_items(meeting.action_items, outputs["action_items"])

    metadata_store = meeting.metadata_store or {}
    metadata_store["last_summary_generated_at"] = datetime.utcnow().isoformat()
    metadata_store["last_summary_generated_by"] = str(user_id)
    metadata_store["last_summary_raw"] = outputs["raw_summary"]
    metadata_store["last_action_items_raw"] = outputs["raw_action_items"]
    meeting.metadata_store = metadata_store
    meeting.updated_by_user_id = user_id

    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    log_entry = record_meeting_log(
        db=db,
        meeting=meeting,
        initiated_by_user_id=user_id,
        event_type="summary_generated",
        payload={
            "action_items": len(outputs["action_items"]),
        },
    )

    followup_draft: Optional[Draft] = None
    if payload.include_followup:
        followup_draft = create_followup_draft(
            db=db,
            meeting=meeting,
            employee=employee,
            user_id=user_id,
            summary=outputs["summary"],
            action_items=outputs["action_items"],
            request=payload,
        )

        record_meeting_log(
            db=db,
            meeting=meeting,
            initiated_by_user_id=user_id,
            event_type="followup_draft_created",
            payload={
                "draft_id": str(followup_draft.id),
            },
        )

    drafts = get_meeting_drafts(db, meeting)
    response: Dict[str, Any] = {
        "summary": meeting.summary,
        "action_items": meeting.action_items,
        "log_id": str(log_entry.id),
        "drafts": [serialize_draft(draft) for draft in drafts],
    }

    return response


@app.get("/drafts")
def list_drafts(
    status: Optional[str] = None,
    draft_type: Optional[str] = None,
    employee_id: Optional[UUID] = None,
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    org_id = UUID(auth["org_id"])
    workspace_scope = current_workspace_id(auth)

    query = db.query(Draft).filter(Draft.org_id == org_id)

    if workspace_scope:
        query = query.join(AIEmployee, Draft.employee_id == AIEmployee.id).filter(AIEmployee.workspace_id == workspace_scope)

    if status:
        normalized_status = status.strip().lower()
        if normalized_status not in DRAFT_STATUS_VALUES:
            raise HTTPException(status_code=400, detail="Status filter is invalid")
        query = query.filter(Draft.status == normalized_status)

    if draft_type:
        normalized_type = draft_type.strip().lower()
        if normalized_type not in ALLOWED_DRAFT_TYPES:
            raise HTTPException(status_code=400, detail="Draft type filter is not supported")
        query = query.filter(Draft.draft_type == normalized_type)

    if employee_id:
        employee = load_employee(employee_id, org_id, db)
        query = query.filter(Draft.employee_id == employee.id)

    drafts = query.order_by(Draft.created_at.desc()).all()
    return [serialize_draft(item) for item in drafts]


@app.get("/drafts/{draft_id}")
def get_draft(
    draft_id: UUID = Path(..., description="Draft identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    org_id = UUID(auth["org_id"])
    draft = load_draft(draft_id, org_id, db)
    return serialize_draft(draft)


@app.post("/employees/{employee_id}/drafts", status_code=status.HTTP_201_CREATED)
def create_draft(
    payload: DraftCreateRequest,
    employee_id: UUID = Path(..., description="Employee identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    instructions = payload.instructions.strip()
    if not instructions:
        raise HTTPException(status_code=400, detail="Instructions are required to produce a draft")

    org_id = UUID(auth["org_id"])
    employee = load_employee(employee_id, org_id, db)
    ensure_employee_active(employee)

    trigger = payload.trigger.strip().lower()
    if trigger not in DRAFT_TRIGGER_VALUES:
        raise HTTPException(status_code=400, detail="Trigger value is not supported")

    task_id = payload.task_id
    if task_id:
        task = (
            db.query(Task)
            .filter(
                Task.id == task_id,
                Task.employee_id == employee.id,
            )
            .first()
        )
        if not task:
            raise HTTPException(status_code=404, detail="Task not found for this employee")

    approval_request_id = payload.approval_request_id
    if approval_request_id:
        approval = (
            db.query(ToolApprovalRequest)
            .filter(
                ToolApprovalRequest.id == approval_request_id,
                ToolApprovalRequest.employee_id == employee.id,
                ToolApprovalRequest.org_id == org_id,
            )
            .first()
        )
        if not approval:
            raise HTTPException(status_code=404, detail="Approval request not found for this employee")

    embedding_service = get_embedding_service()
    ensure_employee_knowledge_indexed(db, embedding_service, employee)

    retrieved = retrieve_knowledge(
        db=db,
        embedding_service=embedding_service,
        employee_id=employee.id,
        org_id=org_id,
        query=instructions,
    )

    retrieved_texts = [item["text"] for item in retrieved if item.get("text")]
    retrieved_sources = []
    for entry in retrieved:
        title = entry.get("title") or "Unnamed source"
        knowledge_type = entry.get("knowledge_type") or "unknown"
        retrieved_sources.append(f"{title} ({knowledge_type})")

    manual_context = [note.strip() for note in payload.context_notes if note.strip()]
    combined_context = retrieved_texts + manual_context

    drafting_service = get_drafting_service()
    draft_output = drafting_service.generate_draft(
        draft_type=payload.draft_type,
        instructions=instructions,
        context=combined_context,
        tone=payload.tone.strip() if payload.tone else None,
        audience=payload.audience.strip() if payload.audience else None,
    )

    metadata_store: Dict[str, Any] = {
        "explanation": draft_output.explanation,
        "tone_prompt": draft_output.tone_prompt,
        "context_sources": draft_output.context_sources,
        "retrieved_sources": retrieved_sources,
        "context_snapshot": retrieved_texts,
        "manual_context": manual_context,
        "instructions": instructions,
        "tone": payload.tone.strip() if payload.tone else None,
        "audience": payload.audience.strip() if payload.audience else None,
        "trigger": trigger,
        "created_by_user": auth.get("user_id"),
        "employee_role": employee.role,
        "employee_status": employee.status,
    }

    created_by_user_id = parse_optional_uuid(auth.get("user_id"))

    draft = Draft(
        org_id=employee.org_id,
        employee_id=employee.id,
        task_id=task_id,
        approval_request_id=approval_request_id,
        draft_type=payload.draft_type,
        title=payload.title.strip() if payload.title else None,
        content=draft_output.content,
        status=DRAFT_STATUS,
        trigger=trigger,
        metadata_store=metadata_store,
        created_by_user_id=created_by_user_id,
        requested_feedback=draft_output.tone_prompt,
    )

    db.add(draft)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to store draft") from exc

    db.refresh(draft)
    return serialize_draft(draft)


@app.patch("/drafts/{draft_id}")
def update_draft(
    payload: DraftUpdateRequest,
    draft_id: UUID = Path(..., description="Draft identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Draft content cannot be empty")

    org_id = UUID(auth["org_id"])
    draft = load_draft(draft_id, org_id, db)

    draft.content = content
    draft.status = DRAFT_STATUS
    draft.reviewed_by_user_id = None
    draft.review_notes = None
    draft.reviewed_at = None

    metadata = draft.metadata_store or {}
    edit_history = metadata.get("edits") or []
    edit_history.append(
        {
            "edited_by": auth.get("user_id"),
            "edited_at": datetime.utcnow().isoformat() + "Z",
        }
    )
    metadata["edits"] = edit_history[-10:]
    draft.metadata_store = metadata

    last_editor_uuid = parse_optional_uuid(auth.get("user_id"))
    if last_editor_uuid:
        draft.created_by_user_id = draft.created_by_user_id or last_editor_uuid

    try:
        db.add(draft)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to update draft") from exc

    db.refresh(draft)
    return serialize_draft(draft)


@app.post("/drafts/{draft_id}/decision")
def review_draft(
    payload: DraftDecisionRequest,
    draft_id: UUID = Path(..., description="Draft identifier"),
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    decision = payload.decision.strip().lower()
    notes = payload.notes.strip() if payload.notes else None

    org_id = UUID(auth["org_id"])
    draft = load_draft(draft_id, org_id, db)

    if decision not in {"approve", "reject"}:
        raise HTTPException(status_code=400, detail="Decision must be approve or reject")

    if decision == "reject" and not notes:
        raise HTTPException(status_code=400, detail="Provide notes when rejecting a draft")

    draft.status = "approved" if decision == "approve" else "rejected"
    draft.review_notes = notes
    draft.reviewed_at = datetime.utcnow()
    reviewer_uuid = parse_optional_uuid(auth.get("user_id"))
    draft.reviewed_by_user_id = reviewer_uuid

    metadata = draft.metadata_store or {}
    history = metadata.get("reviews") or []
    history.append(
        {
            "decision": decision,
            "notes": notes,
            "reviewed_by": auth.get("user_id"),
            "reviewed_at": draft.reviewed_at.isoformat() + "Z" if draft.reviewed_at else None,
        }
    )
    metadata["reviews"] = history[-10:]
    draft.metadata_store = metadata

    try:
        db.add(draft)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to record decision") from exc

    db.refresh(draft)
    return serialize_draft(draft)
