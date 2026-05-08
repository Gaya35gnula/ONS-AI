-- Add personality, department, job_level to ai_employees
ALTER TABLE ai_employees
    ADD COLUMN IF NOT EXISTS personality TEXT,
    ADD COLUMN IF NOT EXISTS department TEXT,
    ADD COLUMN IF NOT EXISTS job_level TEXT;

-- Create employee team members table
CREATE TABLE IF NOT EXISTS employee_team_members (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id UUID NOT NULL REFERENCES ai_employees(id) ON DELETE CASCADE,
    org_id UUID NOT NULL REFERENCES organizations(id),
    member_name TEXT NOT NULL,
    member_email TEXT,
    member_job_title TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_employee_team_members_employee_id ON employee_team_members(employee_id);
