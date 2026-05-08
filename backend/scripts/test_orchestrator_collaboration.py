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
                CREATE TABLE IF NOT EXISTS task_plans (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    task_id UUID NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                    step_order INT NOT NULL,
                    step_type TEXT NOT NULL,
                    payload JSONB,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT NOW(),
                    UNIQUE (task_id, step_order)
                )
                """
            )
        )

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
            operations_employee = db.execute(
                text(
                    """
                    INSERT INTO ai_employees (
                        id,
                        workspace_id,
                        role,
                        system_prompt,
                        status,
                        runtime_state,
                        killed,
                        health_actions,
                        health_waits,
                        health_failures,
                        tools,
                        permissions,
                        max_actions_per_hour,
                        max_artifacts_per_day,
                        action_count_window,
                        artifact_count_day,
                        created_at
                    ) VALUES (
                        gen_random_uuid(),
                        :workspace_id,
                        'operations_coordinator',
                        'You are an operations coordinator AI employee.',
                        'active',
                        'idle',
                        false,
                        0,
                        0,
                        0,
                        '[]'::json,
                        '{}'::json,
                        20,
                        50,
                        0,
                        0,
                        NOW()
                    )
                    RETURNING id
                    """
                ),
                {"workspace_id": WORKSPACE_ID},
            ).scalar()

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
                    'Analyze company finances (orchestrator test)',
                    'Orchestrator collaboration flow test.',
                    'pending',
                    'medium',
                    NOW(),
                    NOW()
                )
                RETURNING id
                """
            ),
            {"workspace_id": WORKSPACE_ID, "employee_id": finance_employee},
        ).scalar()
        db.commit()

        print("health_before:", get_orchestrator_health(db))
        print("run_1:", run_orchestrator_once(db))
        print("run_2:", run_orchestrator_once(db))
        print("run_3:", run_orchestrator_once(db))
        print("health_after:", get_orchestrator_health(db))

        parent = db.execute(
            text("SELECT id, status FROM tasks WHERE id = :task_id"),
            {"task_id": parent_task_id},
        ).fetchone()
        subtasks = db.execute(
            text(
                """
                SELECT id, parent_task_id, task_type, status
                FROM tasks
                WHERE parent_task_id = :task_id
                ORDER BY created_at
                """
            ),
            {"task_id": parent_task_id},
        ).fetchall()
        delegations = db.execute(
            text(
                """
                SELECT id, status, request_type
                FROM employee_delegations
                WHERE parent_task_id = :task_id
                ORDER BY created_at
                """
            ),
            {"task_id": parent_task_id},
        ).fetchall()

        print("parent_task:", parent)
        print("subtasks:", subtasks)
        print("delegations:", delegations)

    finally:
        db.close()


if __name__ == "__main__":
    main()
