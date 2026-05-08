"""Utility script to seed tool_execution_logs with high-risk entries for tests."""
from datetime import datetime, timedelta
from sqlalchemy import text

from backend.database import SessionLocal
from backend.models.tool_execution import ToolExecutionLog

EMPLOYEE_HEX = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"


def seed_high_risk_logs(count: int = 20) -> None:
    session = SessionLocal()
    try:
        employee_id = session.execute(
            text("SELECT id FROM ai_employees WHERE id = :emp"),
            {"emp": EMPLOYEE_HEX},
        ).scalar_one()
        task_id = session.execute(
            text("SELECT id FROM tasks WHERE employee_id = :emp LIMIT 1"),
            {"emp": EMPLOYEE_HEX},
        ).scalar_one()
        workspace_id = session.execute(text("SELECT id FROM workspaces LIMIT 1")).scalar_one()
        operation_id = session.execute(
            text("SELECT id FROM tool_operations WHERE risk_level = 'high' LIMIT 1"),
        ).scalar_one()

        session.query(ToolExecutionLog).filter_by(employee_id=employee_id).delete()
        now = datetime.utcnow()
        for i in range(count):
            log = ToolExecutionLog(
                workspace_id=workspace_id,
                task_id=task_id,
                employee_id=employee_id,
                tool_operation_id=operation_id,
                response_status=200,
                response_time_ms=120,
                success=True,
                retry_count=0,
                created_at=now - timedelta(minutes=30 * i),
            )
            session.add(log)
        session.commit()
        print(f"Seeded {count} high-risk logs for {employee_id}")
    finally:
        session.close()


if __name__ == "__main__":
    seed_high_risk_logs()
