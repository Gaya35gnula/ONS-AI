-- AUDIT LOGGING SYSTEM
-- Production-grade audit trail for all system actions
-- Tracks: who, what, when, with what result

-- Drop existing table if exists
DROP TABLE IF EXISTS audit_logs CASCADE;

-- Create audit_logs table
CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Identity
    org_id UUID NOT NULL,
    user_id UUID NOT NULL,
    employee_id UUID,  -- NULL for system actions like login
    
    -- Action details
    action_type TEXT NOT NULL,  -- "tool_execution", "chat", "login", "approval", "rag_query"
    tool_name TEXT,             -- "jira", "slack", "notion", "gdrive"
    action_name TEXT,           -- "create_issue", "send_message", "search"
    
    -- Data
    input JSONB,                -- Input parameters
    output JSONB,               -- Result data
    
    -- Status
    status TEXT NOT NULL DEFAULT 'success',  -- "success", "failed", "pending"
    error TEXT,                              -- Error message if failed
    
    -- Additional metadata
    metadata_store JSONB DEFAULT '{}',      -- Extra context (e.g., execution_time, ip_address)
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW() NOT NULL
);

-- Indexes for fast queries
CREATE INDEX idx_audit_logs_org_id ON audit_logs(org_id);
CREATE INDEX idx_audit_logs_user_id ON audit_logs(user_id);
CREATE INDEX idx_audit_logs_employee_id ON audit_logs(employee_id);
CREATE INDEX idx_audit_logs_created_at ON audit_logs(created_at DESC);
CREATE INDEX idx_audit_logs_action_type ON audit_logs(action_type);
CREATE INDEX idx_audit_logs_status ON audit_logs(status);

-- Composite index for common queries
CREATE INDEX idx_audit_logs_org_user_created ON audit_logs(org_id, user_id, created_at DESC);

-- Grant permissions
GRANT ALL ON audit_logs TO ai_user;

-- Success message
DO $$
BEGIN
    RAISE NOTICE '✅ Audit logs table created successfully';
END $$;
