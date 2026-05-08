CREATE TABLE IF NOT EXISTS plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id UUID NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    employee_id UUID NOT NULL REFERENCES ai_employees(id) ON DELETE CASCADE,
    plan_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    risk_score DOUBLE PRECISION,
    confidence_score DOUBLE PRECISION,
    status VARCHAR(32) NOT NULL DEFAULT 'draft',
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    approved_at TIMESTAMPTZ,
    CONSTRAINT uq_plan_task UNIQUE (task_id)
);

CREATE INDEX IF NOT EXISTS idx_plans_employee ON plans (employee_id);
CREATE INDEX IF NOT EXISTS idx_plans_status ON plans (status);
