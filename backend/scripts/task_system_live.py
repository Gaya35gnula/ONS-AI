from __future__ import annotations

import os
from dotenv import load_dotenv

from backend.database import SessionLocal
from backend.day13_schema import ensure_day13_schema
from backend.models.agent_task import AgentTask
from backend.models.ai_employee import AIEmployee
from backend.models.employee_training_profile import EmployeeTrainingProfile  # noqa: F401
from backend.models.employee_tool_permission import EmployeeToolPermission
from backend.models.organization import Organization
from backend.models.role_template import RoleTemplate  # noqa: F401
from backend.models.tool_catalog import ToolCatalog
from backend.models.tool_connection import ToolConnection
from backend.models.tool_secret import ToolSecret
from backend.models.workspace import Workspace
from backend.services.task_runner import run_task_cycle_once
from backend.services.tool_catalog_service import seed_tool_catalog
from backend.utils.encryption import encrypt_value


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _ensure_catalog(db, key: str) -> ToolCatalog:
    row = db.query(ToolCatalog).filter(ToolCatalog.key == key).first()
    if row is None:
        raise RuntimeError(f"Tool catalog not found for key={key}")
    return row


def _upsert_connection_with_secrets(
    db,
    *,
    workspace_id,
    catalog: ToolCatalog,
    connection_name: str,
    metadata_json: dict,
    secrets: dict[str, str],
) -> ToolConnection:
    connection = (
        db.query(ToolConnection)
        .filter(
            ToolConnection.workspace_id == workspace_id,
            ToolConnection.tool_catalog_id == catalog.id,
            ToolConnection.connection_name == connection_name,
        )
        .first()
    )
    if connection is None:
        connection = ToolConnection(
            workspace_id=workspace_id,
            tool_catalog_id=catalog.id,
            connection_name=connection_name,
            status="active",
            metadata_json=metadata_json,
        )
        db.add(connection)
        db.flush()
    else:
        connection.status = "active"
        connection.metadata_json = metadata_json

    db.query(ToolSecret).filter(ToolSecret.connection_id == connection.id).delete()
    for secret_key, secret_value in secrets.items():
        db.add(
            ToolSecret(
                workspace_id=workspace_id,
                connection_id=connection.id,
                secret_key=secret_key,
                encrypted_value=encrypt_value(secret_value),
            )
        )
    return connection


def _upsert_permission(db, *, employee_id, workspace_id, connection_id, allowed_actions: list[str]) -> None:
    row = (
        db.query(EmployeeToolPermission)
        .filter(
            EmployeeToolPermission.employee_id == employee_id,
            EmployeeToolPermission.workspace_id == workspace_id,
            EmployeeToolPermission.connection_id == connection_id,
        )
        .first()
    )
    if row is None:
        row = EmployeeToolPermission(
            employee_id=employee_id,
            workspace_id=workspace_id,
            connection_id=connection_id,
            allowed_actions_json=allowed_actions,
            approval_required_actions_json=[],
            blocked_actions_json=[],
        )
        db.add(row)
        return

    row.allowed_actions_json = allowed_actions
    row.approval_required_actions_json = []
    row.blocked_actions_json = []


def _create_employee_with_integrations(db) -> AIEmployee:
    org = Organization(name="Task Runner Org")
    db.add(org)
    db.flush()

    workspace = Workspace(org_id=org.id, name="Task Runner Workspace", status="active")
    db.add(workspace)
    db.flush()

    employee = AIEmployee(
        workspace_id=workspace.id,
        org_id=org.id,
        name="ops_ai",
        role="operations",
        system_prompt="Monitor Jira and report to Slack.",
        status="active",
        runtime_state="idle",
        tools=["jira", "slack"],
    )
    db.add(employee)
    db.flush()

    seed_tool_catalog(db)
    jira_catalog = _ensure_catalog(db, "jira")
    slack_catalog = _ensure_catalog(db, "slack")

    jira_connection = _upsert_connection_with_secrets(
        db,
        workspace_id=workspace.id,
        catalog=jira_catalog,
        connection_name="jira-live",
        metadata_json={"auth_mode": "api_token"},
        secrets={
            "base_url": _require_env("JIRA_BASE_URL"),
            "email": _require_env("JIRA_EMAIL"),
            "api_token": _require_env("JIRA_API_TOKEN"),
        },
    )
    slack_connection = _upsert_connection_with_secrets(
        db,
        workspace_id=workspace.id,
        catalog=slack_catalog,
        connection_name="slack-live",
        metadata_json={},
        secrets={
            "access_token": _require_env("SLACK_BOT_TOKEN"),
        },
    )

    _upsert_permission(
        db,
        employee_id=employee.id,
        workspace_id=workspace.id,
        connection_id=jira_connection.id,
        allowed_actions=["get_tickets", "get_ticket"],
    )
    _upsert_permission(
        db,
        employee_id=employee.id,
        workspace_id=workspace.id,
        connection_id=slack_connection.id,
        allowed_actions=["send_message"],
    )
    db.commit()
    db.refresh(employee)
    return employee


def main() -> None:
    load_dotenv("backend/.env", override=True)
    ensure_day13_schema()

    _require_env("ONS_ENCRYPTION_KEY")
    _require_env("SLACK_TEST_CHANNEL_ID")

    db = SessionLocal()
    try:
        employee = _create_employee_with_integrations(db)
        task = AgentTask(
            workspace_id=employee.workspace_id,
            employee_id=employee.id,
            title="Check Jira every minute",
            input_text="Check Jira tickets and notify Slack",
            schedule="interval",
            interval_seconds=60,
            status="active",
        )
        db.add(task)
        db.commit()

        executed = run_task_cycle_once(db)
        db.refresh(task)

        print(f"TASK_ID={task.id}")
        print(f"EXECUTED={executed}")
        print(f"STATUS={task.status}")
        print(f"LAST_RUN_AT={task.last_run_at.isoformat() if task.last_run_at else 'none'}")
        print("Task system running")
    finally:
        db.close()


if __name__ == "__main__":
    main()
