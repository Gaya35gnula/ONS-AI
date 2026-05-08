-- Migration for Day 9 waiting/resume support and trigger tables.
-- Run against the Postgres database used by the backend.

-- Ensure gen_random_uuid is available (usually via pgcrypto).
CREATE EXTENSION IF NOT EXISTS pgcrypto;

ALTER TABLE tasks ADD COLUMN IF NOT EXISTS wait_reason VARCHAR(100);
ALTER TABLE tasks ADD COLUMN IF NOT EXISTS wait_condition VARCHAR(255);
ALTER TABLE tasks ADD COLUMN IF NOT EXISTS blocked_at TIMESTAMP;

CREATE TABLE IF NOT EXISTS triggers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id UUID NOT NULL REFERENCES organizations(id),
    employee_id UUID NOT NULL REFERENCES ai_employees(id),
    type VARCHAR NOT NULL,
    condition VARCHAR NOT NULL,
    task_id UUID NULL REFERENCES tasks(id),
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    metadata_store JSON DEFAULT '{}'::jsonb,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS trigger_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trigger_id UUID NOT NULL REFERENCES triggers(id),
    org_id UUID NOT NULL REFERENCES organizations(id),
    employee_id UUID NOT NULL REFERENCES ai_employees(id),
    fired_at TIMESTAMP NOT NULL DEFAULT NOW(),
    fired_by_user_id UUID REFERENCES users(id),
    metadata_store JSON DEFAULT '{}'::jsonb
);
