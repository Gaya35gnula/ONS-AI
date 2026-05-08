-- 🧠 Entity Tracking Upgrade
-- Adds structured metadata to conversations for entity resolution

-- Add metadata JSONB column for structured tool execution data
ALTER TABLE conversations 
ADD COLUMN IF NOT EXISTS metadata JSONB DEFAULT '{}';

-- Create GIN index for fast JSONB queries
CREATE INDEX IF NOT EXISTS idx_conversations_metadata ON conversations USING GIN (metadata);

-- Add comments
COMMENT ON COLUMN conversations.metadata IS 'Structured metadata for entity tracking (e.g., {"issue_key": "PROJ-123", "tool": "jira.create_issue", "user": "john@example.com"})';
