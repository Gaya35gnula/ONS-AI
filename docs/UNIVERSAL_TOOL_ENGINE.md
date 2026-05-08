# 🔥 UNIVERSAL TOOL ENGINE

## Overview

The **Universal Tool Engine** is a production-ready AI execution platform that enables AI agents to intelligently select and execute ANY tool based on natural language queries.

**Key Innovation**: Instead of building individual integrations, we built ONE ENGINE that works with:
- ✅ **Nango-based SaaS tools** (Jira, Slack, Gmail, Salesforce, HubSpot, etc.)
- ✅ **Custom REST APIs** (your company's internal APIs)
- ✅ **RAG/Knowledge Search** (internal knowledge bases)

---

## 🚀 Architecture

```
User Query ("Create a Jira issue for login bug")
   ↓
AI Brain (LLM) - Decides which tool to use
   ↓
Universal Tool Engine - Routes to correct executor
   ↓
┌─────────────┬──────────────────┬─────────────────┐
│   Nango     │   Custom APIs    │   RAG/Knowledge │
│   Tools     │                  │                 │
├─────────────┼──────────────────┼─────────────────┤
│ Jira        │ Internal APIs    │ Employee KB     │
│ Slack       │ Company tools    │ Document search │
│ Gmail       │ Custom services  │ Vector search   │
│ Salesforce  │                  │                 │
│ HubSpot     │                  │                 │
│ Zendesk     │                  │                 │
│ ...         │                  │                 │
└─────────────┴──────────────────┴─────────────────┘
   ↓
Result
```

---

## 📁 System Components

### 1. **Tool Registry** (`backend/services/tool_registry.py`)

Central registry defining ALL available tools with metadata:

```python
TOOL_REGISTRY = {
    "jira.create_issue": {
        "type": "nango",
        "provider": "jira",
        "endpoint": "/rest/api/3/issue",
        "method": "POST",
        "description": "Create a new Jira issue",
        "params": {
            "project": {"type": "string", "required": True},
            "summary": {"type": "string", "required": True},
            "issuetype": {"type": "string", "required": True}
        },
        "requires_cloud_id": True
    },
    "slack.send_message": {
        "type": "nango",
        "provider": "slack",
        "endpoint": "/chat.postMessage",
        "method": "POST",
        "description": "Send a Slack message",
        "params": {
            "channel": {"type": "string", "required": True},
            "text": {"type": "string", "required": True}
        }
    },
    "custom.create_order": {
        "type": "custom",
        "url": "https://api.company.com/orders",
        "method": "POST",
        "description": "Create a customer order"
    }
}
```

**Key Functions:**
- `get_tool_definition(tool_name)` - Get tool config
- `list_tools_by_type(tool_type)` - Filter by type
- `get_tools_for_llm()` - Format for AI consumption
- `validate_tool_params(tool_name, params)` - Validate inputs

---

### 2. **Universal Tool Executor** (`backend/services/universal_tool_executor.py`)

Single engine that executes ANY tool through unified interface:

```python
from backend.services.universal_tool_executor import universal_tool_executor

# Execute ANY tool with the same interface
result, summary = universal_tool_executor.execute(
    tool_name="jira.create_issue",
    params={"project": "PROJ", "summary": "Bug fix", "issuetype": "Bug"},
    connection={"connection_id": "conn_abc", "cloud_id": "cloud_123"},
    db=db,
    employee=employee
)
```

**Routing Logic:**
- `type: "nango"` → Routes to Nango proxy (`nango_service.execute_proxy_request`)
- `type: "custom"` → Direct HTTP call with auth
- `type: "rag"` → Internal knowledge search

**Features:**
- ✅ Automatic endpoint templating (`/issue/{issueIdOrKey}`)
- ✅ Special Jira cloudId handling
- ✅ Multiple auth types (Bearer, API Key, Basic)
- ✅ Parameter validation
- ✅ Error handling with fallbacks

---

### 3. **LLM Decision Layer** (`backend/services/llm_tool_decision.py`)

AI brain that decides which tool to use based on natural language:

```python
from backend.services.llm_tool_decision import llm_tool_decision_service

decision = llm_tool_decision_service.decide_tool(
    query="Create a bug ticket for the login issue",
    connected_tools=["jira", "slack"],
    context="Login button not working on mobile",
    employee_tools=None
)

# Returns:
{
    "tool": "jira.create_issue",
    "params": {
        "project": "PROJ",
        "summary": "Login issue on mobile",
        "description": "Login button not working on mobile",
        "issuetype": "Bug"
    },
    "reasoning": "User requested bug ticket creation, Jira is available",
    "confidence": 0.95
}
```

**LLM Prompt Features:**
- Lists all available tools with descriptions
- Considers connected integrations
- Extracts parameters from natural language
- Returns structured JSON with confidence score
- Falls back to knowledge search if unsure

---

### 4. **Agent Execution Pipeline** (`backend/api/agent_execution.py`)

Complete end-to-end AI agent with tool execution:

**Endpoint:** `POST /api/agent/execute`

**Request:**
```json
{
    "query": "Create a Jira ticket for the login bug and send a Slack message to #engineering",
    "employee_id": "uuid-here",
    "conversation_history": []
}
```

**Response:**
```json
{
    "answer": "Created Jira issue PROJ-123 and sent Slack message",
    "tool_used": "jira.create_issue",
    "tool_result": {
        "id": "10001",
        "key": "PROJ-123",
        "self": "https://..."
    },
    "reasoning": "User requested Jira issue creation",
    "confidence": 0.95,
    "sources": []
}
```

**Pipeline Flow:**
```
1. Load employee from database
2. Get RAG context from knowledge base
3. Get user's connected tools
4. LLM decides which tool to use
5. Validate decision (confidence > 0.5)
6. Get tool connection details
7. Execute tool via Universal Executor
8. Generate final answer
9. Return to user
```

---

## 🔥 How to Add New Tools

### Adding a Nango Tool (e.g., GitHub)

1. **Add to Tool Registry** (`tool_registry.py`):

```python
"github.create_issue": {
    "type": "nango",
    "provider": "github",
    "endpoint": "/repos/{owner}/{repo}/issues",
    "method": "POST",
    "description": "Create a GitHub issue",
    "params": {
        "owner": {"type": "string", "required": True},
        "repo": {"type": "string", "required": True},
        "title": {"type": "string", "required": True},
        "body": {"type": "string", "required": False}
    },
    "requires_cloud_id": False
}
```

2. **Connect via Nango UI** (frontend):
```javascript
// User clicks "Connect GitHub" button
Nango.connect("github")
```

3. **Done!** Tool is now available to AI agents.

---

### Adding a Custom API Tool

1. **Add to Tool Registry**:

```python
"custom.create_shipment": {
    "type": "custom",
    "url": "https://api.yourcompany.com/v1/shipments",
    "method": "POST",
    "description": "Create a shipment in internal system",
    "params": {
        "order_id": {"type": "string", "required": True},
        "carrier": {"type": "string", "required": True},
        "tracking_number": {"type": "string", "required": False}
    }
}
```

2. **Save API credentials** (via UI or directly):

```sql
INSERT INTO connections (user_id, tool, connection_id, metadata_json)
VALUES ('user-uuid', 'custom', 'custom-shipment', '{"api_key": "your-api-key", "auth_type": "bearer"}');
```

3. **Done!** Custom tool integrated.

---

## 🧪 Testing the System

### Test Tool Decision (Debug Endpoint)

```bash
curl -X POST http://localhost:8000/api/agent/debug/decision \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Create a high priority Jira issue for the payment bug"
  }'
```

**Response:**
```json
{
    "query": "Create a high priority Jira issue for the payment bug",
    "decision": {
        "tool": "jira.create_issue",
        "params": {
            "summary": "Payment bug",
            "issuetype": "Bug",
            "priority": "High"
        },
        "reasoning": "User requested Jira issue with specific priority",
        "confidence": 0.93
    },
    "connected_tools": ["jira", "slack"]
}
```

---

### Execute Full Agent Query

```bash
curl -X POST http://localhost:8000/api/agent/execute \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Search our docs for API authentication guide",
    "employee_id": "employee-uuid-here"
  }'
```

**Response:**
```json
{
    "answer": "Found 3 knowledge entries matching 'API authentication guide'",
    "tool_used": "knowledge.search",
    "tool_result": {
        "query": "API authentication guide",
        "matches": [
            {"knowledge_id": "...", "title": "API Auth Guide"},
            {"knowledge_id": "...", "title": "OAuth Setup"},
            {"knowledge_id": "...", "title": "JWT Tokens"}
        ],
        "count": 3
    },
    "reasoning": "User query matches knowledge search pattern",
    "confidence": 0.88
}
```

---

### Get Available Tools

```bash
curl http://localhost:8000/api/agent/tools/available \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

**Response:**
```json
{
    "available_tools": {
        "jira.create_issue": {
            "description": "Create a new Jira issue",
            "type": "nango",
            "provider": "jira",
            "connected": true
        },
        "slack.send_message": {
            "description": "Send a Slack message",
            "type": "nango",
            "provider": "slack",
            "connected": true
        },
        "knowledge.search": {
            "description": "Search employee knowledge base",
            "type": "rag",
            "connected": true
        }
    },
    "connected_providers": ["jira", "slack"],
    "total_tools": 3
}
```

---

## 🔐 Security & Authentication

### Connection Management

All tool connections stored per-user in `connections` table:

```sql
CREATE TABLE connections (
    id UUID PRIMARY KEY,
    user_id TEXT NOT NULL,
    org_id TEXT,
    tool TEXT NOT NULL,              -- Provider name (jira, slack, etc.)
    connection_id TEXT NOT NULL,     -- Nango connection ID
    provider_config_key TEXT,
    cloud_id TEXT,                   -- For Jira
    metadata_json JSONB,
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    UNIQUE (user_id, tool)
);
```

### Authentication Flow

1. **User authenticates** → JWT token with `user_id`, `org_id`
2. **Tool execution** → Fetches connection for authenticated user
3. **Nango proxy** → Uses user's `connection_id` for API calls
4. **Custom APIs** → Uses user's stored `api_key`

**No cross-user data leakage** - all connections are user-scoped.

---

## 📊 Monitoring & Logging

### Tool Execution Logs

Every tool execution should be logged for:
- Debugging failed executions
- Auditing AI actions
- Usage analytics
- Billing/cost tracking

**TODO:** Add to `tool_executions` table:
```sql
CREATE TABLE tool_executions (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL,
    employee_id UUID,
    tool_name TEXT NOT NULL,
    params JSONB,
    result JSONB,
    success BOOLEAN,
    error_message TEXT,
    execution_time_ms INTEGER,
    created_at TIMESTAMP
);
```

---

## 🚀 Production Deployment

### Environment Variables Required

```bash
# .env
NANGO_SECRET_KEY=your_nango_secret_key
NANGO_BASE_URL=https://api.nango.dev
OPENAI_API_KEY=your_openai_key
OPENAI_BASE_URL=https://api.openai.com/v1
LLM_DECISION_MODEL=gpt-4o-mini  # or gpt-4
```

### Performance Optimization

1. **Cache tool definitions** - Registry rarely changes
2. **Connection pooling** - Reuse HTTP connections
3. **Retry logic** - Handle transient failures
4. **Rate limiting** - Respect API limits
5. **Async execution** - For multi-tool queries

---

## 🔥 Product Differentiation

### vs. n8n / Zapier / Make.com

| Feature | Them | Us |
|---------|------|-----|
| Execution | Workflow triggers | **AI decides in real-time** |
| Tool selection | Manual mapping | **Natural language → tool** |
| Custom APIs | Limited | **Full REST API support** |
| Knowledge | External only | **Built-in RAG search** |
| Multi-step | Pre-defined flows | **Dynamic decision tree** |

**Key Advantage:** We don't just execute workflows - **our AI DECIDES what to do** based on context.

---

## 📝 Future Enhancements

### Phase 2: Multi-Tool Execution
- Execute multiple tools in sequence
- Tool chaining (Jira → Slack → Email)
- Parallel tool execution

### Phase 3: Tool Learning
- Track success/failure rates
- Learn user preferences
- Optimize tool selection

### Phase 4: Custom Tool Builder
- No-code tool definition UI
- Auto-generate tool specs from OpenAPI
- Test tool execution in playground

---

## 🎯 Success Metrics

Track these KPIs:
- ✅ Tool execution success rate (target: >95%)
- ✅ LLM decision accuracy (target: >90%)
- ✅ Average tool response time (target: <2s)
- ✅ Number of connected tools per user (target: 5+)
- ✅ Daily tool executions per user (engagement metric)

---

## 📚 API Reference

### Core Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/agent/execute` | POST | Execute agent query with tool |
| `/api/agent/tools/available` | GET | List available tools |
| `/api/agent/debug/decision` | POST | Test tool decision (debug) |
| `/api/nango/connections` | GET | List user connections |
| `/api/nango/save-connection` | POST | Save tool connection |
| `/api/nango/delete-connection` | DELETE | Remove connection |

---

## 🔥 Summary

The **Universal Tool Engine** transforms your AI workforce platform from:

❌ **Feature builder** (individual integrations)  
➡️  
✅ **Platform builder** (universal execution engine)

Now you can support:
- **ANY SaaS tool** via Nango
- **ANY custom API** with standard auth
- **ANY knowledge source** via RAG
- **ANY new tool** in <5 minutes

**This is production-ready, scalable, and extensible.** 🚀

---

**Built with:**
- Python 3.11
- FastAPI
- Nango OAuth
- OpenAI GPT-4
- PostgreSQL
- SQLAlchemy
