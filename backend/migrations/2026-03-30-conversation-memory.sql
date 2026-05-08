-- 🗨️ Conversation Memory Migration
-- Adds table for storing AI employee conversation history

-- Create conversations table
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    employee_id UUID NOT NULL REFERENCES ai_employees(id) ON DELETE CASCADE,
    org_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'ai', 'tool', 'system')),
    content TEXT NOT NULL,
    tool_name VARCHAR(100),
    confidence VARCHAR(10),
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Create indexes for fast queries
CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_conversations_employee_id ON conversations(employee_id);
CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON conversations(created_at);
CREATE INDEX IF NOT EXISTS idx_conversation_lookup ON conversations(user_id, employee_id, created_at);

-- Add comments for documentation
COMMENT ON TABLE conversations IS 'Stores conversation history between users and AI employees';
COMMENT ON COLUMN conversations.role IS 'Message role: user (human), ai (employee response), tool (tool execution), or system (system message)';
COMMENT ON COLUMN conversations.tool_name IS 'Optional: which tool was used if role=tool';
COMMENT ON COLUMN conversations.confidence IS 'Optional: AI confidence score (e.g., "0.85") if role=ai';
COMMENT ON COLUMN conversations.workspace_id IS 'Optional: workspace context for the conversation';
