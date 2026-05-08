from __future__ import annotations

from sqlalchemy import text

from backend.database import engine


DDL_STATEMENTS = [
    """
    ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS org_id UUID REFERENCES organizations(id);
    """,
    """
    ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS name TEXT;
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_workspaces_org_id ON workspaces(org_id);
    """,
    """
    UPDATE workspaces w
    SET org_id = source.org_id
    FROM (
        SELECT workspace_id, MIN(org_id::text)::uuid AS org_id
        FROM ai_employees
        WHERE workspace_id IS NOT NULL
        GROUP BY workspace_id
    ) AS source
    WHERE w.id = source.workspace_id
      AND w.org_id IS NULL;
    """,
    """
    ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS killed BOOLEAN DEFAULT FALSE;
    """,
    """
    ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS health_actions INTEGER DEFAULT 0;
    """,
    """
    ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS health_waits INTEGER DEFAULT 0;
    """,
    """
    ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS health_failures INTEGER DEFAULT 0;
    """,
    """
    ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS max_actions_per_hour INTEGER DEFAULT 20;
    """,
    """
    ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS max_artifacts_per_day INTEGER DEFAULT 50;
    """,
    """
    ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS action_window_start TIMESTAMP;
    """,
    """
    ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS action_count_window INTEGER DEFAULT 0;
    """,
    """
    ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS artifact_count_day INTEGER DEFAULT 0;
    """,
    """
    ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS artifact_count_day_date DATE;
    """,
    """
    ALTER TABLE tasks ADD COLUMN IF NOT EXISTS task_type VARCHAR(50) DEFAULT 'general';
    """,
    """
    ALTER TABLE tasks ADD COLUMN IF NOT EXISTS wait_reason VARCHAR;
    """,
    """
    ALTER TABLE tasks ADD COLUMN IF NOT EXISTS wait_condition VARCHAR;
    """,
    """
    ALTER TABLE tasks ADD COLUMN IF NOT EXISTS blocked_at TIMESTAMP;
    """,
    """
    ALTER TABLE tasks ADD COLUMN IF NOT EXISTS parent_task_id UUID REFERENCES tasks(id);
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_tasks_parent_task_id ON tasks(parent_task_id);
    """,
    """
    CREATE TABLE IF NOT EXISTS task_artifacts (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        task_id UUID NOT NULL REFERENCES tasks(id),
        employee_id UUID NOT NULL REFERENCES ai_employees(id),
        org_id UUID NOT NULL REFERENCES organizations(id),
        artifact_type VARCHAR NOT NULL,
        content TEXT DEFAULT '',
        metadata JSON DEFAULT '{}'::jsonb,
        created_at TIMESTAMP NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS task_logs (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        task_id UUID NOT NULL REFERENCES tasks(id),
        event VARCHAR NOT NULL,
        payload JSON DEFAULT '{}'::jsonb,
        created_at TIMESTAMP NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS approvals (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        task_id UUID NOT NULL REFERENCES tasks(id),
        status VARCHAR NOT NULL DEFAULT 'pending',
        metadata JSON DEFAULT '{}'::jsonb,
        created_at TIMESTAMP NOT NULL DEFAULT NOW(),
        decided_at TIMESTAMP,
        decided_by UUID REFERENCES users(id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS role_templates (
        id UUID PRIMARY KEY,
        name TEXT UNIQUE NOT NULL,
        description TEXT NOT NULL,
        default_behavior_profile JSONB NOT NULL,
        default_approval_posture TEXT CHECK (
            default_approval_posture IN ('always_ask', 'ask_on_risk', 'ask_on_exception')
        ) NOT NULL,
        risk_level TEXT CHECK (risk_level IN ('low', 'medium', 'high')) NOT NULL,
        created_at TIMESTAMP DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS agent_memory (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        workspace_id UUID NOT NULL,
        employee_id UUID NOT NULL,
        memory_type TEXT NOT NULL,
        content JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMP NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_agent_memory_employee_created
    ON agent_memory (employee_id, created_at DESC);
    """,
    """
    CREATE TABLE IF NOT EXISTS agent_tasks (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
        employee_id UUID NOT NULL REFERENCES ai_employees(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        input_text TEXT NOT NULL,
        schedule TEXT NOT NULL DEFAULT 'once',
        interval_seconds INTEGER,
        trigger_connector TEXT,
        trigger_config JSONB NOT NULL DEFAULT '{}'::jsonb,
        status TEXT NOT NULL DEFAULT 'active',
        runtime_state JSONB NOT NULL DEFAULT '{}'::jsonb,
        last_run_at TIMESTAMP,
        created_at TIMESTAMP NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_agent_tasks_status_created
    ON agent_tasks (status, created_at DESC);
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_agent_tasks_workspace_employee
    ON agent_tasks (workspace_id, employee_id);
    """,
    """
    ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS role_template_id UUID REFERENCES role_templates(id);
    """,
    """
    ALTER TABLE ai_employees
    ADD COLUMN IF NOT EXISTS training_profile_id UUID;
    """,
    """
    CREATE TABLE IF NOT EXISTS knowledge_sources (
        id UUID PRIMARY KEY,
        org_id UUID NOT NULL REFERENCES organizations(id),
        type TEXT CHECK (type IN ('pdf', 'doc', 'url', 'wiki')) NOT NULL,
        source_uri TEXT NOT NULL,
        version TEXT,
        created_at TIMESTAMP DEFAULT NOW()
    );
    """,
    """
    ALTER TABLE employee_knowledge ADD COLUMN IF NOT EXISTS knowledge_source_id UUID REFERENCES knowledge_sources(id);
    """,
    """
    ALTER TABLE employee_knowledge ADD COLUMN IF NOT EXISTS priority INTEGER DEFAULT 0;
    """,
    """
    ALTER TABLE employee_knowledge_chunks ADD COLUMN IF NOT EXISTS knowledge_source_id UUID REFERENCES knowledge_sources(id);
    """,
    """
    CREATE TABLE IF NOT EXISTS tool_operations (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        tool_id UUID NOT NULL REFERENCES tool_definitions(id),
        operation_name TEXT NOT NULL,
        description TEXT NOT NULL,
        risk_level TEXT CHECK (risk_level IN ('low', 'medium', 'high')) NOT NULL,
        requires_approval_default BOOLEAN NOT NULL DEFAULT FALSE,
        is_reversible BOOLEAN NOT NULL DEFAULT TRUE,
        is_read_only BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TIMESTAMP NOT NULL DEFAULT NOW(),
        UNIQUE(tool_id, operation_name)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS employee_tool_skills (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        employee_id UUID NOT NULL REFERENCES ai_employees(id),
        org_id UUID NOT NULL REFERENCES organizations(id),
        tool_operation_id UUID NOT NULL REFERENCES tool_operations(id),
        enabled BOOLEAN NOT NULL DEFAULT TRUE,
        approval_required_override BOOLEAN,
        max_actions_per_day INTEGER,
        notes TEXT,
        created_at TIMESTAMP NOT NULL DEFAULT NOW(),
        UNIQUE(employee_id, tool_operation_id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS autonomy_policies (
        employee_id UUID PRIMARY KEY REFERENCES ai_employees(id),
        mode TEXT CHECK (
            mode IN (
                'always_ask',
                'ask_on_risk',
                'ask_on_exception',
                'auto_future'
            )
        ) NOT NULL,
        max_actions_per_window INTEGER,
        requires_artifact BOOLEAN DEFAULT TRUE,
        created_at TIMESTAMP DEFAULT NOW()
    );
    """,
    """
    INSERT INTO autonomy_policies (employee_id, mode, max_actions_per_window, requires_artifact)
    SELECT id, 'always_ask', NULL, TRUE FROM ai_employees
    ON CONFLICT (employee_id) DO NOTHING;
    """,
]


def ensure_day13_schema() -> None:
    with engine.begin() as conn:
        for stmt in DDL_STATEMENTS:
            conn.execute(text(stmt))
