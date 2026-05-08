import uuid

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database import SessionLocal, engine
from backend.models.tool_execution import ToolExecutionLog

WORKSPACE_ID = "2a17df27-a92d-40da-953e-6e2bb61aaf07"
TOOL_OPERATION_ID = "8675ae13-ad68-41cb-b868-46568004de57"


def insert_success_log() -> None:
    db: Session = SessionLocal()
    try:
        log = ToolExecutionLog(
            workspace_id=WORKSPACE_ID,
            task_id=uuid.uuid4(),
            employee_id=uuid.uuid4(),
            tool_operation_id=TOOL_OPERATION_ID,
            response_status=200,
            response_time_ms=280,
            success=True,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        print(f"Success log stored ✔ {log.id}")
    finally:
        db.close()


def insert_failure_log() -> None:
    db: Session = SessionLocal()
    try:
        log = ToolExecutionLog(
            workspace_id=WORKSPACE_ID,
            task_id=uuid.uuid4(),
            employee_id=uuid.uuid4(),
            tool_operation_id=TOOL_OPERATION_ID,
            response_status=502,
            response_time_ms=1450,
            success=False,
            error_message="simulated gateway timeout",
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        print(f"Failure log stored ✔ {log.id}")
    finally:
        db.close()


def invalid_tool_operation_blocked() -> None:
    db: Session = SessionLocal()
    try:
        log = ToolExecutionLog(
            workspace_id=WORKSPACE_ID,
            task_id=uuid.uuid4(),
            employee_id=uuid.uuid4(),
            tool_operation_id=str(uuid.uuid4()),
            success=True,
        )
        db.add(log)
        db.commit()
        print("Invalid tool_operation_id unexpectedly succeeded ✖")
    except IntegrityError:
        db.rollback()
        print("Invalid tool_operation_id blocked ✔")
    finally:
        db.close()


def cascade_delete_logs() -> None:
    with engine.begin() as conn:
        temp_workspace_id = conn.execute(
            text(
                """
                INSERT INTO workspaces (name, status)
                VALUES ('Execution Log Cascade', 'active')
                RETURNING id
                """
            )
        ).scalar_one()

    db: Session = SessionLocal()
    try:
        log = ToolExecutionLog(
            workspace_id=temp_workspace_id,
            task_id=uuid.uuid4(),
            employee_id=uuid.uuid4(),
            tool_operation_id=TOOL_OPERATION_ID,
            success=True,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        log_id = log.id
    finally:
        db.close()

    with engine.begin() as conn:
        conn.execute(text("DELETE FROM workspaces WHERE id = :id"), {"id": temp_workspace_id})

    with engine.begin() as conn:
        remaining = conn.execute(
            text("SELECT COUNT(*) FROM tool_execution_logs WHERE id = :id"),
            {"id": str(log_id)},
        ).scalar_one()

    print(f"Cascade removed log? {'Yes' if remaining == 0 else 'No'}")


def run() -> None:
    insert_success_log()
    insert_failure_log()
    invalid_tool_operation_blocked()
    cascade_delete_logs()


if __name__ == "__main__":
    run()
