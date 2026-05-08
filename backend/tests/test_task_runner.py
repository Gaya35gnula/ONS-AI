from __future__ import annotations

from uuid import uuid4

from backend.models.agent_task import AgentTask
from backend.services.task_runner import _mark_task_failure, _mark_task_success


def _make_task() -> AgentTask:
    return AgentTask(
        workspace_id=uuid4(),
        employee_id=uuid4(),
        title="Task",
        input_text="Do work",
        schedule="interval",
        interval_seconds=60,
        status="active",
        runtime_state={},
    )


def test_mark_task_failure_disables_after_threshold(monkeypatch) -> None:
    monkeypatch.setenv("AGENT_TASK_FAILURE_DISABLE_THRESHOLD", "2")
    task = _make_task()

    _mark_task_failure(task, "first error")
    assert task.status == "active"
    assert (task.runtime_state or {}).get("consecutive_failures") == 1

    _mark_task_failure(task, "second error")
    assert task.status == "disabled"
    assert (task.runtime_state or {}).get("consecutive_failures") == 2
    assert "disabled_reason" in (task.runtime_state or {})


def test_mark_task_success_resets_failure_state() -> None:
    task = _make_task()
    task.runtime_state = {
        "consecutive_failures": 3,
        "last_error": "boom",
        "disabled_reason": "Auto-disabled",
        "disabled_at": "2026-01-01T00:00:00",
    }

    _mark_task_success(task, {"status": "completed", "evaluation": {"success": True}, "result": {"x": 1}})
    state = task.runtime_state or {}

    assert state.get("consecutive_failures") == 0
    assert "last_error" not in state
    assert "disabled_reason" not in state
    assert "disabled_at" not in state
    assert state.get("last_status") == "completed"
