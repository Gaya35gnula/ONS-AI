from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from backend.models.ai_employee import AIEmployee
from backend.models.draft import Draft
from backend.models.employee_training_profile import EmployeeTrainingProfile
from backend.models.meeting import Meeting
from backend.models.task import Task
from backend.models.task_artifact import TaskArtifact
from backend.models.tool_execution import ToolApprovalRequest
from backend.models.workflow import Workflow, WorkflowRun
from backend.models.workspace import Workspace
from backend.tenancy import (
    require_approval_access,
    require_artifact_access,
    require_draft_access,
    require_employee_access,
    require_meeting_access,
    require_task_access,
    require_training_profile_access,
    require_workflow_access,
    require_workflow_run_access,
    require_workspace_access,
)


def _query_with_result(result):
    query = MagicMock()
    query.filter.return_value = query
    query.join.return_value = query
    query.first.return_value = result
    return query


def _build_db(result_map):
    db = MagicMock()
    db.query.side_effect = lambda model: result_map[model]
    return db


def test_require_workspace_access_rejects_cross_org() -> None:
    org_id = uuid4()
    other_org_id = uuid4()
    workspace_id = uuid4()
    workspace = SimpleNamespace(id=workspace_id, org_id=other_org_id)

    db = _build_db({Workspace: _query_with_result(workspace)})
    user = {"org_id": str(org_id), "workspace_id": None}

    with pytest.raises(HTTPException) as exc:
        require_workspace_access(db, user, workspace_id)

    assert exc.value.status_code == 404


def test_require_employee_access_rejects_workspace_scope_mismatch() -> None:
    org_id = uuid4()
    user_workspace_id = uuid4()
    employee_workspace_id = uuid4()
    employee_id = uuid4()
    employee = SimpleNamespace(id=employee_id, org_id=org_id, workspace_id=employee_workspace_id)

    db = _build_db({AIEmployee: _query_with_result(employee)})
    user = {"org_id": str(org_id), "workspace_id": str(user_workspace_id)}

    with pytest.raises(HTTPException) as exc:
        require_employee_access(db, user, employee_id)

    assert exc.value.status_code == 404


def test_require_employee_access_allows_matching_workspace_scope() -> None:
    org_id = uuid4()
    workspace_id = uuid4()
    employee_id = uuid4()
    employee = SimpleNamespace(id=employee_id, org_id=org_id, workspace_id=workspace_id)
    workspace = SimpleNamespace(id=workspace_id, org_id=org_id)

    db = _build_db(
        {
            AIEmployee: _query_with_result(employee),
            Workspace: _query_with_result(workspace),
        }
    )
    user = {"org_id": str(org_id), "workspace_id": str(workspace_id)}

    resolved = require_employee_access(db, user, employee_id)

    assert resolved.id == employee_id


def test_require_task_access_rejects_cross_workspace_scope() -> None:
    org_id = uuid4()
    user_workspace_id = uuid4()
    task_workspace_id = uuid4()
    task_id = uuid4()
    task = SimpleNamespace(id=task_id, workspace_id=task_workspace_id, employee_id=uuid4())
    workspace = SimpleNamespace(id=task_workspace_id, org_id=org_id)

    db = _build_db(
        {
            Task: _query_with_result(task),
            Workspace: _query_with_result(workspace),
        }
    )
    user = {"org_id": str(org_id), "workspace_id": str(user_workspace_id)}

    with pytest.raises(HTTPException) as exc:
        require_task_access(db, user, task_id)

    assert exc.value.status_code == 403


def test_require_training_profile_access_enforces_workspace_scope() -> None:
    org_id = uuid4()
    user_workspace_id = uuid4()
    profile_workspace_id = uuid4()
    profile_id = uuid4()
    profile = SimpleNamespace(id=profile_id, workspace_id=profile_workspace_id)
    workspace = SimpleNamespace(id=profile_workspace_id, org_id=org_id)

    db = _build_db(
        {
            EmployeeTrainingProfile: _query_with_result(profile),
            Workspace: _query_with_result(workspace),
        }
    )
    user = {"org_id": str(org_id), "workspace_id": str(user_workspace_id)}

    with pytest.raises(HTTPException) as exc:
        require_training_profile_access(db, user, profile_id)

    assert exc.value.status_code == 403


def test_require_draft_access_rejects_cross_workspace_scope() -> None:
    org_id = uuid4()
    user_workspace_id = uuid4()
    employee_workspace_id = uuid4()
    draft_id = uuid4()
    employee_id = uuid4()
    draft = SimpleNamespace(id=draft_id, org_id=org_id, employee_id=employee_id)
    employee = SimpleNamespace(id=employee_id, org_id=org_id, workspace_id=employee_workspace_id)

    db = _build_db(
        {
            Draft: _query_with_result(draft),
            AIEmployee: _query_with_result(employee),
        }
    )
    user = {"org_id": str(org_id), "workspace_id": str(user_workspace_id)}

    with pytest.raises(HTTPException) as exc:
        require_draft_access(db, user, draft_id)

    assert exc.value.status_code == 404


def test_require_meeting_access_rejects_cross_workspace_scope() -> None:
    org_id = uuid4()
    user_workspace_id = uuid4()
    employee_workspace_id = uuid4()
    meeting_id = uuid4()
    employee_id = uuid4()
    meeting = SimpleNamespace(id=meeting_id, org_id=org_id, employee_id=employee_id)
    employee = SimpleNamespace(id=employee_id, org_id=org_id, workspace_id=employee_workspace_id)

    db = _build_db(
        {
            Meeting: _query_with_result(meeting),
            AIEmployee: _query_with_result(employee),
        }
    )
    user = {"org_id": str(org_id), "workspace_id": str(user_workspace_id)}

    with pytest.raises(HTTPException) as exc:
        require_meeting_access(db, user, meeting_id)

    assert exc.value.status_code == 404


def test_require_workflow_and_run_reject_cross_workspace_scope() -> None:
    org_id = uuid4()
    user_workspace_id = uuid4()
    employee_workspace_id = uuid4()
    workflow_id = uuid4()
    run_id = uuid4()
    employee_id = uuid4()

    workflow = SimpleNamespace(id=workflow_id, org_id=org_id, employee_id=employee_id)
    run = SimpleNamespace(id=run_id, org_id=org_id, employee_id=employee_id)
    employee = SimpleNamespace(id=employee_id, org_id=org_id, workspace_id=employee_workspace_id)

    db = _build_db(
        {
            Workflow: _query_with_result(workflow),
            WorkflowRun: _query_with_result(run),
            AIEmployee: _query_with_result(employee),
        }
    )
    user = {"org_id": str(org_id), "workspace_id": str(user_workspace_id)}

    with pytest.raises(HTTPException) as workflow_exc:
        require_workflow_access(db, user, workflow_id)
    with pytest.raises(HTTPException) as run_exc:
        require_workflow_run_access(db, user, run_id)

    assert workflow_exc.value.status_code == 404
    assert run_exc.value.status_code == 404


def test_require_approval_and_artifact_reject_cross_workspace_scope() -> None:
    org_id = uuid4()
    user_workspace_id = uuid4()
    employee_workspace_id = uuid4()
    approval_id = uuid4()
    artifact_id = uuid4()
    employee_id = uuid4()

    approval = SimpleNamespace(id=approval_id, org_id=org_id, employee_id=employee_id)
    artifact = SimpleNamespace(id=artifact_id, org_id=org_id, employee_id=employee_id)
    employee = SimpleNamespace(id=employee_id, org_id=org_id, workspace_id=employee_workspace_id)

    db = _build_db(
        {
            ToolApprovalRequest: _query_with_result(approval),
            TaskArtifact: _query_with_result(artifact),
            AIEmployee: _query_with_result(employee),
        }
    )
    user = {"org_id": str(org_id), "workspace_id": str(user_workspace_id)}

    with pytest.raises(HTTPException) as approval_exc:
        require_approval_access(db, user, approval_id)
    with pytest.raises(HTTPException) as artifact_exc:
        require_artifact_access(db, user, artifact_id)

    assert approval_exc.value.status_code == 404
    assert artifact_exc.value.status_code == 404


def test_secondary_helpers_allow_same_tenant_scope() -> None:
    org_id = uuid4()
    workspace_id = uuid4()
    employee_id = uuid4()
    draft_id = uuid4()
    meeting_id = uuid4()
    workflow_id = uuid4()
    run_id = uuid4()
    approval_id = uuid4()
    artifact_id = uuid4()

    employee = SimpleNamespace(id=employee_id, org_id=org_id, workspace_id=workspace_id)
    workspace = SimpleNamespace(id=workspace_id, org_id=org_id)

    db = _build_db(
        {
            Draft: _query_with_result(SimpleNamespace(id=draft_id, org_id=org_id, employee_id=employee_id)),
            Meeting: _query_with_result(SimpleNamespace(id=meeting_id, org_id=org_id, employee_id=employee_id)),
            Workflow: _query_with_result(SimpleNamespace(id=workflow_id, org_id=org_id, employee_id=employee_id)),
            WorkflowRun: _query_with_result(SimpleNamespace(id=run_id, org_id=org_id, employee_id=employee_id)),
            ToolApprovalRequest: _query_with_result(SimpleNamespace(id=approval_id, org_id=org_id, employee_id=employee_id)),
            TaskArtifact: _query_with_result(SimpleNamespace(id=artifact_id, org_id=org_id, employee_id=employee_id)),
            AIEmployee: _query_with_result(employee),
            Workspace: _query_with_result(workspace),
        }
    )
    user = {"org_id": str(org_id), "workspace_id": str(workspace_id)}

    assert require_draft_access(db, user, draft_id).id == draft_id
    assert require_meeting_access(db, user, meeting_id).id == meeting_id
    assert require_workflow_access(db, user, workflow_id).id == workflow_id
    assert require_workflow_run_access(db, user, run_id).id == run_id
    assert require_approval_access(db, user, approval_id).id == approval_id
    assert require_artifact_access(db, user, artifact_id).id == artifact_id
