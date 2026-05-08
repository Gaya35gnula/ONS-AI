-- Tool connection architecture migration (Phase 1)
-- Adds catalog, workspace connection enrichment, employee permissions,
-- and execution/approval logging extensions.

CREATE TABLE IF NOT EXISTS tool_catalog (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    key TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    auth_type TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    icon_url TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

ALTER TABLE tool_connections
    ADD COLUMN IF NOT EXISTS tool_catalog_id UUID REFERENCES tool_catalog(id) ON DELETE CASCADE,
    ADD COLUMN IF NOT EXISTS created_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS external_account_id TEXT,
    ADD COLUMN IF NOT EXISTS external_account_name TEXT,
    ADD COLUMN IF NOT EXISTS metadata_json JSONB,
    ADD COLUMN IF NOT EXISTS last_tested_at TIMESTAMP,
    ADD COLUMN IF NOT EXISTS last_error TEXT,
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP NOT NULL DEFAULT NOW();

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'uq_workspace_tool_connection'
    ) THEN
        ALTER TABLE tool_connections
            ADD CONSTRAINT uq_workspace_tool_connection
            UNIQUE (workspace_id, tool_catalog_id, connection_name);
    END IF;
END $$;

ALTER TABLE tool_secrets
    RENAME COLUMN tool_connection_id TO connection_id;

ALTER TABLE tool_secrets
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP NOT NULL DEFAULT NOW();

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'uq_tool_secret'
    ) THEN
        ALTER TABLE tool_secrets
            ADD CONSTRAINT uq_tool_secret UNIQUE (connection_id, secret_key);
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS employee_tool_permissions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id UUID NOT NULL REFERENCES ai_employees(id) ON DELETE CASCADE,
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    connection_id UUID NOT NULL REFERENCES tool_connections(id) ON DELETE CASCADE,
    allowed_actions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    approval_required_actions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    blocked_actions_json JSONB,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_employee_connection_permission UNIQUE (employee_id, connection_id)
);

ALTER TABLE tool_execution_logs
    ADD COLUMN IF NOT EXISTS connection_id UUID REFERENCES tool_connections(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS tool_key TEXT,
    ADD COLUMN IF NOT EXISTS action_name TEXT,
    ADD COLUMN IF NOT EXISTS request_payload_json JSONB,
    ADD COLUMN IF NOT EXISTS response_payload_json JSONB,
    ADD COLUMN IF NOT EXISTS execution_status TEXT NOT NULL DEFAULT 'queued',
    ADD COLUMN IF NOT EXISTS started_at TIMESTAMP,
    ADD COLUMN IF NOT EXISTS completed_at TIMESTAMP,
    ADD COLUMN IF NOT EXISTS duration_ms INTEGER,
    ADD COLUMN IF NOT EXISTS approval_request_id UUID;

ALTER TABLE tool_execution_logs
    ALTER COLUMN success SET DEFAULT FALSE;

ALTER TABLE tool_approval_requests
    ADD COLUMN IF NOT EXISTS workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
    ADD COLUMN IF NOT EXISTS task_id UUID,
    ADD COLUMN IF NOT EXISTS connection_id UUID REFERENCES tool_connections(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS tool_key TEXT,
    ADD COLUMN IF NOT EXISTS action_name TEXT,
    ADD COLUMN IF NOT EXISTS request_payload_json JSONB,
    ADD COLUMN IF NOT EXISTS reason TEXT,
    ADD COLUMN IF NOT EXISTS created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP NOT NULL DEFAULT NOW();

INSERT INTO tool_catalog (key, name, category, auth_type, description, status)
VALUES
    ('slack', 'Slack', 'communication', 'oauth2', 'Workspace messaging and collaboration connector.', 'active'),
    ('jira', 'Jira', 'project_management', 'api_token', 'Issue and project tracking connector.', 'active'),
    ('postgres', 'PostgreSQL', 'database', 'database', 'Read-safe analytics connector for PostgreSQL.', 'active'),
    ('gdrive', 'Google Drive', 'file_storage', 'oauth2', 'File access and ingestion connector.', 'active')
ON CONFLICT (key) DO NOTHING;
