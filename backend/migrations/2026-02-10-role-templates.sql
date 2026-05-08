-- Role template backbone for V2.5 schema alignment.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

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

ALTER TABLE ai_employees
    ADD COLUMN IF NOT EXISTS role_template_id UUID REFERENCES role_templates(id);
