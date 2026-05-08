-- Day 11 Safety Controls
-- Adds rate limits and safety events table; extends employee state controls.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS max_actions_per_hour INTEGER NOT NULL DEFAULT 20;
ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS max_artifacts_per_day INTEGER NOT NULL DEFAULT 50;
ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS action_window_start TIMESTAMP;
ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS action_count_window INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS artifact_count_day INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_employees ADD COLUMN IF NOT EXISTS artifact_count_day_date DATE;

CREATE TABLE IF NOT EXISTS safety_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id UUID NOT NULL REFERENCES organizations(id),
    employee_id UUID NOT NULL REFERENCES ai_employees(id),
    event_type VARCHAR NOT NULL,
    message VARCHAR NOT NULL,
    metadata_store JSON DEFAULT '{}'::jsonb,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
