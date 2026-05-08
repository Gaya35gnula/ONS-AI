-- Tool Configuration System (2026-03-31)
-- Universal configuration storage for all integrated tools
-- Enables smart defaults, cross-tool workflows, and intelligent employee behavior

-- =====================================================
-- TABLE: tool_configurations
-- Stores fetched configuration from each tool
-- =====================================================
CREATE TABLE IF NOT EXISTS tool_configurations (
    id SERIAL PRIMARY KEY,
    workspace_id UUID NOT NULL,
    connector_id INTEGER NOT NULL REFERENCES tool_connections(id) ON DELETE CASCADE,
    connector_type VARCHAR(100) NOT NULL, -- jira, slack, notion, hubspot, etc.
    
    -- Configuration metadata
    config_type VARCHAR(100) NOT NULL, -- 'projects', 'channels', 'databases', 'pipelines', etc.
    config_data JSONB NOT NULL, -- Actual configuration data from the tool
    
    -- Timestamps
    fetched_at TIMESTAMP DEFAULT NOW(),
    expires_at TIMESTAMP, -- For cache invalidation
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    
    UNIQUE(connector_id, config_type),
    CONSTRAINT fk_workspace FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
);

CREATE INDEX idx_tool_config_workspace ON tool_configurations(workspace_id);
CREATE INDEX idx_tool_config_connector ON tool_configurations(connector_id);
CREATE INDEX idx_tool_config_type ON tool_configurations(connector_type, config_type);

-- =====================================================
-- TABLE: tool_defaults
-- User-configured defaults per workspace and tool
-- =====================================================
CREATE TABLE IF NOT EXISTS tool_defaults (
    id SERIAL PRIMARY KEY,
    workspace_id UUID NOT NULL,
    connector_id INTEGER NOT NULL REFERENCES tool_connections(id) ON DELETE CASCADE,
    connector_type VARCHAR(100) NOT NULL,
    
    -- Default settings
    defaults JSONB NOT NULL, -- e.g., {"default_project": "PROJ", "default_issue_type": "Task"}
    
    -- Field mappings for cross-tool workflows
    field_mappings JSONB, -- e.g., {"priority": {"high": "P1", "medium": "P2"}}
    
    -- Automation rules
    auto_actions JSONB, -- e.g., [{"when": "issue_created", "then": "notify_slack"}]
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    
    UNIQUE(workspace_id, connector_id),
    CONSTRAINT fk_workspace_defaults FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
);

CREATE INDEX idx_tool_defaults_workspace ON tool_defaults(workspace_id);
CREATE INDEX idx_tool_defaults_connector ON tool_defaults(connector_id);

-- =====================================================
-- TABLE: tool_usage_patterns
-- Learning system for employee behavior optimization
-- =====================================================
CREATE TABLE IF NOT EXISTS tool_usage_patterns (
    id SERIAL PRIMARY KEY,
    workspace_id UUID NOT NULL,
    employee_id UUID,
    connector_type VARCHAR(100) NOT NULL,
    
    -- Usage context
    action_type VARCHAR(100) NOT NULL, -- 'create_issue', 'send_message', etc.
    context_data JSONB, -- What was the user request?
    
    -- Chosen configuration
    used_config JSONB NOT NULL, -- What values were actually used?
    
    -- Success metrics
    success BOOLEAN DEFAULT TRUE,
    user_feedback INTEGER, -- 1-5 rating if provided
    
    created_at TIMESTAMP DEFAULT NOW(),
    
    CONSTRAINT fk_workspace_patterns FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
);

CREATE INDEX idx_usage_patterns_workspace ON tool_usage_patterns(workspace_id);
CREATE INDEX idx_usage_patterns_employee ON tool_usage_patterns(employee_id);
CREATE INDEX idx_usage_patterns_action ON tool_usage_patterns(connector_type, action_type);

-- =====================================================
-- TABLE: cross_tool_workflows
-- Define workflows that span multiple tools
-- =====================================================
CREATE TABLE IF NOT EXISTS cross_tool_workflows (
    id SERIAL PRIMARY KEY,
    workspace_id UUID NOT NULL,
    
    -- Workflow definition
    name VARCHAR(255) NOT NULL,
    description TEXT,
    trigger_tool VARCHAR(100) NOT NULL, -- Which tool initiates this workflow
    trigger_event VARCHAR(100) NOT NULL, -- What event triggers it (e.g., 'issue_created')
    
    -- Workflow steps
    steps JSONB NOT NULL, -- Array of steps: [{"tool": "slack", "action": "send_message", "config": {...}}]
    
    -- Status
    enabled BOOLEAN DEFAULT TRUE,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    
    CONSTRAINT fk_workspace_workflows FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
);

CREATE INDEX idx_workflows_workspace ON cross_tool_workflows(workspace_id);
CREATE INDEX idx_workflows_trigger ON cross_tool_workflows(trigger_tool, trigger_event, enabled);

-- =====================================================
-- Trigger: Update timestamps
-- =====================================================
CREATE OR REPLACE FUNCTION update_tool_config_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tool_configurations_updated
    BEFORE UPDATE ON tool_configurations
    FOR EACH ROW
    EXECUTE FUNCTION update_tool_config_timestamp();

CREATE TRIGGER tool_defaults_updated
    BEFORE UPDATE ON tool_defaults
    FOR EACH ROW
    EXECUTE FUNCTION update_tool_config_timestamp();

CREATE TRIGGER cross_tool_workflows_updated
    BEFORE UPDATE ON cross_tool_workflows
    FOR EACH ROW
    EXECUTE FUNCTION update_tool_config_timestamp();

-- =====================================================
-- Comments for documentation
-- =====================================================
COMMENT ON TABLE tool_configurations IS 'Stores fetched configuration metadata from integrated tools (projects, channels, etc.)';
COMMENT ON TABLE tool_defaults IS 'User-configured default settings for each tool to enable smart behavior';
COMMENT ON TABLE tool_usage_patterns IS 'Tracks usage patterns to learn and optimize employee behavior over time';
COMMENT ON TABLE cross_tool_workflows IS 'Defines automated workflows that span multiple integrated tools';
