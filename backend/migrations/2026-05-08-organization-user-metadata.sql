-- Add onboarding metadata to organizations
ALTER TABLE organizations
    ADD COLUMN IF NOT EXISTS workspace_name TEXT,
    ADD COLUMN IF NOT EXISTS employee_count INTEGER,
    ADD COLUMN IF NOT EXISTS industry TEXT,
    ADD COLUMN IF NOT EXISTS timezone TEXT;

-- Add full_name to users
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS full_name TEXT;

-- Add Stripe billing columns to organizations
ALTER TABLE organizations
    ADD COLUMN IF NOT EXISTS stripe_customer_id TEXT,
    ADD COLUMN IF NOT EXISTS subscription_status TEXT DEFAULT 'free',
    ADD COLUMN IF NOT EXISTS plan TEXT DEFAULT 'free';
