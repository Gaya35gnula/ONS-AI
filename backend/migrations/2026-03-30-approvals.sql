-- ============================================
-- APPROVALS TABLE - ACTION APPROVAL SYSTEM
-- Created: 2026-03-30
-- ============================================

-- Drop table if exists (for clean migration)
DROP TABLE IF EXISTS approvals CASCADE;

-- Create approvals table
CREATE TABLE approvals (
    id VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
    user_id VARCHAR(255) NOT NULL,
    employee_id UUID NOT NULL,
    org_id VARCHAR(255),
    workspace_id VARCHAR(255),
    
    -- Action details
    tool VARCHAR(255) NOT NULL,
    params JSONB NOT NULL DEFAULT '{}',
    risk_level VARCHAR(50) NOT NULL DEFAULT 'low',
    
    -- Multi-step context
    is_multi_step BOOLEAN DEFAULT FALSE,
    plan JSONB,
    step_number INTEGER,
    
    -- Approval status
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    
    -- Approval decision
    approved_by VARCHAR(255),
    approved_at TIMESTAMP,
    rejection_reason TEXT,
    
    -- Execution results
    executed BOOLEAN DEFAULT FALSE,
    execution_result JSONB,
    execution_error TEXT,
    
    -- Timestamps
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Foreign key constraints
    CONSTRAINT fk_approval_employee FOREIGN KEY (employee_id) REFERENCES ai_employees(id) ON DELETE CASCADE
);

-- Create indexes for fast queries
CREATE INDEX idx_approvals_user_id ON approvals(user_id);
CREATE INDEX idx_approvals_employee_id ON approvals(employee_id);
CREATE INDEX idx_approvals_status ON approvals(status);
CREATE INDEX idx_approvals_created_at ON approvals(created_at DESC);
CREATE INDEX idx_approvals_user_status ON approvals(user_id, status);

-- Create updated_at trigger
CREATE OR REPLACE FUNCTION update_approvals_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_approvals_updated_at
    BEFORE UPDATE ON approvals
    FOR EACH ROW
    EXECUTE FUNCTION update_approvals_updated_at();

-- ============================================
-- APPROVAL STATS VIEW (for analytics)
-- ============================================

CREATE OR REPLACE VIEW approval_stats AS
SELECT 
    user_id,
    employee_id,
    status,
    risk_level,
    COUNT(*) as count,
    DATE_TRUNC('day', created_at) as date
FROM approvals
GROUP BY user_id, employee_id, status, risk_level, DATE_TRUNC('day', created_at);

-- Grant permissions
GRANT SELECT, INSERT, UPDATE ON approvals TO ai_user;
GRANT SELECT ON approval_stats TO ai_user;
