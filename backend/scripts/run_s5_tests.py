import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Tuple
from datetime import datetime

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

# Ensure executor uses offline reasoning fallback during tests
os.environ["OPENAI_API_KEY"] = ""
os.environ["EXECUTOR_TEST_MODE"] = "1"

from dependencies import SessionLocal  # noqa: E402
from main import run_action_executor  # noqa: E402
from models.ai_employee import AIEmployee  # noqa: E402
from models.plan import Plan  # noqa: E402
from models.task import Task  # noqa: E402
from models.task_artifact import TaskArtifact  # noqa: E402


def create_task(session: SessionLocal, employee: AIEmployee, title: str, task_type: str) -> Task:
    task = Task(
        employee_id=employee.id,
        title=title,
        description=f"{title} validation run",
        status="planning",
        task_type=task_type,
    )
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def ensure_plan_ready(session: SessionLocal, employee: AIEmployee, task: Task) -> None:
    plan = Plan(
        task_id=task.id,
        employee_id=employee.id,
        plan_json={},
        risk_score=0.1,
        confidence_score=0.95,
        status="approved",
        approved_at=datetime.utcnow(),
    )
    session.add(plan)
    session.commit()


def get_plan_status(session: SessionLocal, task_id) -> Tuple[str, str]:
    plan = session.query(Plan).filter(Plan.task_id == task_id).one_or_none()
    if not plan:
        return "missing", ""
    return plan.status, str(plan.id)


def get_artifact_counts(session: SessionLocal, task_id) -> Counter:
    rows = (
        session.query(TaskArtifact.artifact_type)
        .filter(TaskArtifact.task_id == task_id)
        .all()
    )
    return Counter(row[0] for row in rows)


def test_forced_crash(session: SessionLocal, employee: AIEmployee) -> Dict[str, Any]:
    session.refresh(employee)
    task = create_task(session, employee, "S5 Test 1", "general")
    ensure_plan_ready(session, employee, task)

    os.environ["FORCE_EXECUTOR_CRASH"] = "1"
    error_name = None
    try:
        run_action_executor(task, employee, employee.org_id, session)
    except Exception as exc:  # noqa: BLE001
        error_name = exc.__class__.__name__
    finally:
        os.environ.pop("FORCE_EXECUTOR_CRASH", None)

    session.refresh(task)
    plan_status, plan_id = get_plan_status(session, task.id)
    artifacts = get_artifact_counts(session, task.id)
    stuck_working = session.query(Task).filter(Task.status == "working").count() > 0

    return {
        "task_id": str(task.id),
        "task_status": task.status,
        "plan_status": plan_status,
        "plan_id": plan_id,
        "failure_artifact": artifacts.get("failure", 0) > 0,
        "stuck_working": stuck_working,
        "error": error_name,
    }


def test_unknown_type(session: SessionLocal, employee: AIEmployee) -> Dict[str, Any]:
    session.refresh(employee)
    task = create_task(session, employee, "S5 Test 2", "unknown_type")
    ensure_plan_ready(session, employee, task)

    error_name = None
    try:
        run_action_executor(task, employee, employee.org_id, session)
    except Exception as exc:  # noqa: BLE001
        error_name = exc.__class__.__name__

    session.refresh(task)
    plan_status, plan_id = get_plan_status(session, task.id)
    artifacts = get_artifact_counts(session, task.id)

    return {
        "task_id": str(task.id),
        "task_status": task.status,
        "plan_status": plan_status,
        "plan_id": plan_id,
        "failure_artifact": artifacts.get("failure", 0) > 0,
        "completion_artifact": artifacts.get("completion", 0) > 0,
        "error": error_name,
    }


def test_tool_failure(session: SessionLocal, employee: AIEmployee) -> Dict[str, Any]:
    session.refresh(employee)
    task = create_task(session, employee, "S5 Test 3", "tool_failure")
    ensure_plan_ready(session, employee, task)

    error_name = None
    try:
        run_action_executor(task, employee, employee.org_id, session)
    except Exception as exc:  # noqa: BLE001
        error_name = exc.__class__.__name__

    session.refresh(task)
    plan_status, plan_id = get_plan_status(session, task.id)
    artifacts = get_artifact_counts(session, task.id)
    non_failure_artifacts = sum(count for art_type, count in artifacts.items() if art_type != "failure")

    return {
        "task_id": str(task.id),
        "task_status": task.status,
        "plan_status": plan_status,
        "plan_id": plan_id,
        "failure_artifact": artifacts.get("failure", 0) > 0,
        "tool_failure_artifact": artifacts.get("tool_failure", 0) > 0,
        "partial_artifacts": non_failure_artifacts > 0,
        "error": error_name,
    }


def test_double_execution(session: SessionLocal, employee: AIEmployee) -> Dict[str, Any]:
    session.refresh(employee)
    task = create_task(session, employee, "S5 Test 4", "general")
    ensure_plan_ready(session, employee, task)

    first_error = None
    try:
        run_action_executor(task, employee, employee.org_id, session)
    except Exception as exc:  # noqa: BLE001
        first_error = exc.__class__.__name__

    session.refresh(task)
    artifacts_initial = get_artifact_counts(session, task.id)
    initial_count = sum(artifacts_initial.values())

    session.refresh(employee)
    second_error = None
    try:
        run_action_executor(task, employee, employee.org_id, session)
    except Exception as exc:  # noqa: BLE001
        second_error = exc.__class__.__name__

    session.refresh(task)
    plan_status, plan_id = get_plan_status(session, task.id)
    artifacts_after = get_artifact_counts(session, task.id)
    after_count = sum(artifacts_after.values())

    return {
        "task_id": str(task.id),
        "first_error": first_error,
        "second_error": second_error,
        "artifacts_initial": initial_count,
        "artifacts_after": after_count,
        "duplicate_artifacts": after_count > initial_count,
        "task_status": task.status,
        "plan_status": plan_status,
        "plan_id": plan_id,
    }


def main() -> None:
    session = SessionLocal()
    try:
        employee = session.query(AIEmployee).first()
        if not employee:
            raise RuntimeError("No AI employees found for tests")

        test_map = {
            "forced_crash": test_forced_crash,
            "unknown_type": test_unknown_type,
            "tool_failure": test_tool_failure,
            "double_execution": test_double_execution,
        }

        selected = list(test_map.keys())
        if len(sys.argv) > 1:
            arg = sys.argv[1].strip().lower()
            alias_map = {
                "test1": "forced_crash",
                "test2": "unknown_type",
                "test3": "tool_failure",
                "test4": "double_execution",
                "run_forced_crash": "forced_crash",
                "run_unknown_type": "unknown_type",
                "run_tool_failure": "tool_failure",
                "run_double_execution": "double_execution",
            }
            normalized = alias_map.get(arg, arg)
            if normalized not in test_map:
                raise ValueError(f"Unknown test selector: {sys.argv[1]}")
            selected = [normalized]

        results = {name: test_map[name](session, employee) for name in selected}
        print(json.dumps(results, indent=2))
    finally:
        session.close()


if __name__ == "__main__":
    main()
