ALTER TABLE workspaces
    ADD COLUMN IF NOT EXISTS org_id UUID REFERENCES organizations(id);

ALTER TABLE workspaces
    ADD COLUMN IF NOT EXISTS name TEXT;

CREATE INDEX IF NOT EXISTS ix_workspaces_org_id ON workspaces(org_id);

UPDATE workspaces w
SET org_id = source.org_id
FROM (
    SELECT workspace_id, MIN(org_id) AS org_id
    FROM ai_employees
    WHERE workspace_id IS NOT NULL
    GROUP BY workspace_id
) AS source
WHERE w.id = source.workspace_id
  AND w.org_id IS NULL;
