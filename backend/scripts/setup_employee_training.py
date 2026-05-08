from sqlalchemy import text

from backend.database import SessionLocal

WORKSPACE_ID = "ce4e08ec-4207-415a-b01d-331b0e7b7bbf"


def main() -> None:
    db = SessionLocal()
    try:
        db.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS workspaces (
                    id UUID PRIMARY KEY,
                    name TEXT,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT now()
                )
                """
            )
        )

        db.execute(
            text(
                """
                INSERT INTO workspaces (id, name, status)
                VALUES (:workspace_id, 'Phase2 Workspace', 'active')
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {"workspace_id": WORKSPACE_ID},
        )

        resolved_workspace_id = db.execute(
            text(
                """
                SELECT id
                FROM workspaces
                WHERE id = :workspace_id
                """
            ),
            {"workspace_id": WORKSPACE_ID},
        ).scalar()

        if resolved_workspace_id is None:
            resolved_workspace_id = db.execute(
                text(
                    """
                    SELECT id
                    FROM workspaces
                    ORDER BY created_at DESC NULLS LAST
                    LIMIT 1
                    """
                )
            ).scalar()

        if resolved_workspace_id is None:
            raise RuntimeError("No workspace available for training profile setup")

        db.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS employee_training_profiles (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    role TEXT NOT NULL,
                    instructions TEXT,
                    autonomy_level TEXT CHECK (autonomy_level IN ('low','medium','high')),
                    created_at TIMESTAMP DEFAULT NOW()
                )
                """
            )
        )

        db.execute(text("ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS training_profile_id UUID"))
        db.execute(text("ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS workspace_id UUID"))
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

        db.execute(
            text(
                """
                UPDATE tasks
                SET workspace_id = :workspace_id
                WHERE workspace_id IS NULL
                """
            ),
            {"workspace_id": resolved_workspace_id},
        )

        db.execute(
            text(
                """
                UPDATE ai_employees
                SET workspace_id = :workspace_id
                WHERE workspace_id IS NULL
                """
            ),
            {"workspace_id": resolved_workspace_id},
        )

        db.execute(
            text(
                """
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1
                        FROM pg_constraint
                        WHERE conname = 'ai_employees_training_profile_fk'
                    ) THEN
                        ALTER TABLE ai_employees
                        ADD CONSTRAINT ai_employees_training_profile_fk
                        FOREIGN KEY (training_profile_id)
                        REFERENCES employee_training_profiles(id);
                    END IF;
                END
                $$
                """
            )
        )

        db.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS training_knowledge (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    training_profile_id UUID REFERENCES employee_training_profiles(id) ON DELETE CASCADE,
                    title TEXT,
                    content TEXT
                )
                """
            )
        )

        db.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS training_tool_skills (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    training_profile_id UUID REFERENCES employee_training_profiles(id) ON DELETE CASCADE,
                    tool_id UUID REFERENCES tool_registry(id),
                    allowed_operations TEXT[]
                )
                """
            )
        )

        profile_id = db.execute(
            text(
                """
                SELECT id
                FROM employee_training_profiles
                WHERE workspace_id = :workspace_id
                  AND name = 'Finance Analyst Training'
                LIMIT 1
                """
            ),
                        {"workspace_id": resolved_workspace_id},
        ).scalar()

        if profile_id is None:
            profile_id = db.execute(
                text(
                    """
                    INSERT INTO employee_training_profiles (
                        workspace_id,
                        name,
                        role,
                        instructions,
                        autonomy_level
                    )
                    VALUES (
                        :workspace_id,
                        'Finance Analyst Training',
                        'finance_analyst',
                        'Analyze company expenses, detect anomalies, and generate financial summaries.',
                        'medium'
                    )
                    RETURNING id
                    """
                ),
                {"workspace_id": resolved_workspace_id},
            ).scalar()

        knowledge_entries = [
            ("Expense policy", "All expenses above $5,000 require manager approval before booking."),
            ("Vendor approval rules", "Only approved vendors from procurement policy may be used."),
            ("Budget limits", "Department monthly overspend threshold is 10% before escalation."),
            ("Accounting practices", "Use accrual accounting and classify anomalies by category and variance."),
        ]

        for title, content in knowledge_entries:
            exists = db.execute(
                text(
                    """
                    SELECT 1
                    FROM training_knowledge
                    WHERE training_profile_id = :training_profile_id
                      AND title = :title
                    LIMIT 1
                    """
                ),
                {"training_profile_id": profile_id, "title": title},
            ).scalar()
            if not exists:
                db.execute(
                    text(
                        """
                        INSERT INTO training_knowledge (
                            training_profile_id,
                            title,
                            content
                        ) VALUES (
                            :training_profile_id,
                            :title,
                            :content
                        )
                        """
                    ),
                    {
                        "training_profile_id": profile_id,
                        "title": title,
                        "content": content,
                    },
                )

        tool_id = db.execute(
            text(
                """
                SELECT id
                FROM tool_registry
                ORDER BY created_at
                LIMIT 1
                """
            )
        ).scalar()

        if tool_id is not None:
            skill_exists = db.execute(
                text(
                    """
                    SELECT 1
                    FROM training_tool_skills
                    WHERE training_profile_id = :training_profile_id
                      AND tool_id = :tool_id
                    LIMIT 1
                    """
                ),
                {
                    "training_profile_id": profile_id,
                    "tool_id": tool_id,
                },
            ).scalar()

            if not skill_exists:
                db.execute(
                    text(
                        """
                        INSERT INTO training_tool_skills (
                            training_profile_id,
                            tool_id,
                            allowed_operations
                        ) VALUES (
                            :training_profile_id,
                            :tool_id,
                            ARRAY['query_transactions', 'generate_report']::text[]
                        )
                        """
                    ),
                    {
                        "training_profile_id": profile_id,
                        "tool_id": tool_id,
                    },
                )

        db.execute(
            text(
                """
                UPDATE ai_employees
                SET training_profile_id = :training_profile_id
                WHERE role = 'finance_analyst'
                  AND training_profile_id IS NULL
                """
            ),
            {
                "training_profile_id": profile_id,
            },
        )

        finance_employee_id = db.execute(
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

        if finance_employee_id is not None:
            seed_task_exists = db.execute(
                text(
                    """
                    SELECT 1
                    FROM tasks
                    WHERE employee_id = :employee_id
                      AND task_type = 'analyze_expenses'
                    LIMIT 1
                    """
                ),
                {"employee_id": finance_employee_id},
            ).scalar()

            if not seed_task_exists:
                db.execute(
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
                            'analyze_expenses',
                            '{"month":"2026-03"}'::jsonb,
                            'Analyze March expenses',
                            'Analyze expenses, detect anomalies, and produce report.',
                            'planning',
                            'medium',
                            NOW(),
                            NOW()
                        )
                        """
                    ),
                    {
                        "workspace_id": resolved_workspace_id,
                        "employee_id": finance_employee_id,
                    },
                )

        db.commit()

        profile_check = db.execute(
            text(
                """
                SELECT id, name, role, autonomy_level
                FROM employee_training_profiles
                WHERE id = :profile_id
                """
            ),
            {"profile_id": profile_id},
        ).fetchone()
        knowledge_count = db.execute(
            text(
                """
                SELECT COUNT(*)
                FROM training_knowledge
                WHERE training_profile_id = :profile_id
                """
            ),
            {"profile_id": profile_id},
        ).scalar()
        skill_count = db.execute(
            text(
                """
                SELECT COUNT(*)
                FROM training_tool_skills
                WHERE training_profile_id = :profile_id
                """
            ),
            {"profile_id": profile_id},
        ).scalar()

        print("training_profile:", profile_check)
        print("knowledge_count:", knowledge_count)
        print("tool_skill_count:", skill_count)

    finally:
        db.close()


if __name__ == "__main__":
    main()
