from sqlalchemy import text

from backend.database import SessionLocal
from backend.services.orchestrator import get_orchestrator_health, run_orchestrator_once

WORKSPACE_ID = "ce4e08ec-4207-415a-b01d-331b0e7b7bbf"


def main() -> None:
    db = SessionLocal()
    try:
        db.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS employee_delegations (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    workspace_id UUID REFERENCES workspaces(id),
                    parent_task_id UUID REFERENCES tasks(id),
                    requesting_employee_id UUID REFERENCES ai_employees(id),
                    target_employee_id UUID REFERENCES ai_employees(id),
                    request_type TEXT,
                    payload JSONB,
                    status TEXT DEFAULT 'pending'
                        CHECK (status IN ('pending', 'accepted', 'completed', 'failed')),
                    created_at TIMESTAMP DEFAULT NOW()
                )
                """
            )
        )

        db.execute(text("ALTER TABLE tasks ADD COLUMN IF NOT EXISTS parent_task_id UUID REFERENCES tasks(id)"))
        db.execute(text("ALTER TABLE tasks ADD COLUMN IF NOT EXISTS workspace_id UUID"))
        db.execute(text("ALTER TABLE tasks ADD COLUMN IF NOT EXISTS payload JSONB"))
        db.execute(text("ALTER TABLE tasks ADD COLUMN IF NOT EXISTS completed_at TIMESTAMP"))

        db.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS artifacts (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                    task_id UUID NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                    employee_id UUID NOT NULL REFERENCES ai_employees(id) ON DELETE CASCADE,
                    artifact_type TEXT NOT NULL,
                    content JSONB NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW()
                )
                """
            )
        )

        finance_employee = db.execute(
            text(
                """
                SELECT id
                FROM ai_employees
                WHERE LOWER(REPLACE(role, ' ', '_')) = 'finance_analyst'
                ORDER BY created_at DESC
                LIMIT 1
                """
            )
        ).scalar()
        operations_employee = db.execute(
            text(
                """
                SELECT id
                FROM ai_employees
                WHERE LOWER(REPLACE(role, ' ', '_')) = 'operations_coordinator'
                ORDER BY created_at DESC
                LIMIT 1
                """
            )
        ).scalar()

        if finance_employee is None:
            raise RuntimeError("No finance employee found")

        if operations_employee is None:
            operations_employee = finance_employee

        parent_task_id = db.execute(
            text(
                """
                INSERT INTO tasks (
                    id,
                    workspace_id,
                    employee_id,
                    task_type,
                    payload,
                    title,
                    description,
                    status,
                    priority,
                    created_at,
                    updated_at
                ) VALUES (
                    gen_random_uuid(),
                    :workspace_id,
                    :employee_id,
                    'analyze_company_finances',
                    '{"month":"2026-03"}'::jsonb,
                    'Hardening test parent',
                    'Stale delegation hardening test.',
                    'waiting_for_subtask',
                    'medium',
                    NOW(),
                    NOW()
                )
                RETURNING id
                """
            ),
            {"workspace_id": WORKSPACE_ID, "employee_id": finance_employee},
        ).scalar()

        subtask_id = db.execute(
            text(
                """
                INSERT INTO tasks (
                    id,
                    parent_task_id,
                    workspace_id,
                    employee_id,
                    task_type,
                    payload,
                    title,
                    description,
                    status,
                    priority,
                    created_at,
                    updated_at
                ) VALUES (
                    gen_random_uuid(),
                    :parent_task_id,
                    :workspace_id,
                    :employee_id,
                    'inventory_analysis',
                    '{}'::jsonb,
                    'Hardening test subtask',
                    'Subtask for stale delegation timeout test.',
                    'planning',
                    'medium',
                    NOW(),
                    NOW()
                )
                RETURNING id
                """
            ),
            {
                "parent_task_id": parent_task_id,
                "workspace_id": WORKSPACE_ID,
                "employee_id": operations_employee,
            },
        ).scalar()

        delegation_id = db.execute(
            text(
                """
                INSERT INTO employee_delegations (
                    workspace_id,
                    parent_task_id,
                    requesting_employee_id,
                    target_employee_id,
                    request_type,
                    payload,
                    status,
                    created_at
                ) VALUES (
                    :workspace_id,
                    :parent_task_id,
                    :requesting_employee_id,
                    :target_employee_id,
                    'inventory_analysis',
                    CAST(:delegation_payload AS jsonb),
                    'accepted',
                    NOW() - INTERVAL '31 minutes'
                )
                RETURNING id
                """
            ),
            {
                "workspace_id": WORKSPACE_ID,
                "parent_task_id": parent_task_id,
                "requesting_employee_id": finance_employee,
                "target_employee_id": operations_employee,
                "delegation_payload": '{"subtask_id": "' + str(subtask_id) + '"}',
            },
        ).scalar()

        db.commit()

        print("health_before:", get_orchestrator_health(db))
        print("run:", run_orchestrator_once(db))
        print("health_after:", get_orchestrator_health(db))

        parent_status = db.execute(
            text("SELECT status FROM tasks WHERE id = :id"),
            {"id": parent_task_id},
        ).scalar()
        subtask_status = db.execute(
            text("SELECT status FROM tasks WHERE id = :id"),
            {"id": subtask_id},
        ).scalar()
        delegation_status = db.execute(
            text("SELECT status FROM employee_delegations WHERE id = :id"),
            {"id": delegation_id},
        ).scalar()
        timeout_artifacts = db.execute(
            text(
                """
                SELECT artifact_type, content
                FROM artifacts
                WHERE task_id = :task_id
                  AND artifact_type = 'delegation_timeout'
                ORDER BY created_at DESC
                LIMIT 1
                """
            ),
            {"task_id": parent_task_id},
        ).fetchall()

        print("parent_status:", parent_status)
        print("subtask_status:", subtask_status)
        print("delegation_status:", delegation_status)
        print("timeout_artifacts:", timeout_artifacts)

    finally:
        db.close()


if __name__ == "__main__":
    main()
