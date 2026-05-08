from sqlalchemy import text

from database import Base, engine
from models.ai_employee import AIEmployee
from models.role_template import RoleTemplate
from models.draft import Draft
from models.employee_knowledge import EmployeeKnowledge, EmployeeKnowledgeChunk
from models.knowledge_source import KnowledgeSource
from models.execution_log import ExecutionLog
from models.meeting import Meeting, MeetingDraftLink, MeetingLog
from models.organization import Organization
from models.task import Task
from models.user import User
from models.tool import EmployeeToolAssignment, ToolDefinition
from models.tool_catalog import ToolCatalog
from models.tool_connection import ToolConnection
from models.tool_secret import ToolSecret
from models.employee_tool_permission import EmployeeToolPermission
from models.tool_execution import ToolApprovalRequest, ToolExecutionLog
from models.trigger import Trigger, TriggerEvent
from models.safety_event import SafetyEvent
from models.workflow import Workflow, WorkflowRun, WorkflowRunLog
from models.task_decision import TaskDecision
from models.agent_memory import AgentMemory
from models.agent_task import AgentTask

with engine.connect() as connection:
	try:
		connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
	except Exception as exc:  # pragma: no cover - extension may be unavailable locally
		print("Warning: pgvector extension not installed - proceeding without enabling vector support.")
		print(f"Details: {exc}")

Base.metadata.create_all(bind=engine)
