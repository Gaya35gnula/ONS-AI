# AI Employee Jira - Intelligent Testing Guide

## 🎯 What Changed: From Rule-Based to Intelligent

### BEFORE (Phase 12 - Rule-Based):
```
User: "Users cannot login using Google"
    ↓
Keyword detection: "cannot", "login" → create_issue
    ↓
Extract params via regex
    ↓
Execute Jira API
    ↓
Response: "Created PROJ-123"

User: "Assign it to Rahul"
    ↓
❌ FAILED - No memory, "it" is undefined
```

### AFTER (Phase 13 - Intelligent):
```
User: "Users cannot login using Google"
    ↓
Memory: Store user message
    ↓
LLM (GPT-4): Selects jira.create_issue
                Extracts: {
                  issue_type: "Bug",
                  priority: "High",
                  summary: "Users cannot login using Google"
                }
    ↓
Execute Jira API
    ↓
Memory: Store issue_key="PROJ-123"
    ↓
Response: "✅ I've created a Jira ticket: **PROJ-123**..."

User: "Assign it to Rahul"
    ↓
Memory: Add user message
Memory: Resolve "it" → "PROJ-123" ✅
    ↓
LLM (GPT-4): Selects jira.assign_issue
                Extracts: {
                  issue_key: "PROJ-123",
                  assignee: "Rahul"
                }
    ↓
Execute Jira API
    ↓
Memory: Store assignee="Rahul"
    ↓
Response: "👤 Assigned issue **PROJ-123** to **Rahul**..."
```

## 🧠 Intelligence Components

### 1. Conversation Memory (`conversation_memory.py`)
- **Entity Storage**: Tracks issues, assignees, projects
- **Reference Resolution**: "it", "that issue", "the bug" → actual IDs
- **History Tracking**: Last 20 messages for context
- **Context Summarization**: Human-readable summaries for LLM

### 2. LLM Tool Selector (`llm_tool_selector.py`)
- **OpenAI GPT-4**: Primary intelligence engine
- **Temperature**: 0.1 (precise, deterministic)
- **Prompt Engineering**: Detailed instructions for tool selection
- **Fallback**: Rule-based logic if OpenAI unavailable
- **Output**: `{tool, params, reasoning, confidence}`

### 3. Tool Executor (`jira_tool_executor.py`)
- **Actions**: create_issue, update_issue, assign_issue
- **Real API Calls**: Via existing JiraConnector
- **Natural Language**: Generates human-like responses
- **Error Handling**: Graceful failures with clear messages

### 4. 8-Step Workflow (`jira_ai_employee.py`)
1. Add user message to memory
2. Resolve entity references ("it" → "PROJ-123")
3. Build context for LLM
4. LLM selects tool + extracts params
5. Execute via Jira API
6. Store result in memory
7. Generate natural response
8. Add AI response to memory

## 🧪 Testing Instructions

### Prerequisites
```bash
# 1. Set OpenAI API key (required for LLM intelligence)
export OPENAI_API_KEY="sk-..."

# 2. Verify backend is running
curl http://localhost:8000/health
# Expected: {"status":"ok"}

# 3. Get your employee_id from database or UI
# Replace {employee_id} in examples below
```

### Test Scenario 1: Create Bug Issue

**Request:**
```bash
curl -X POST http://localhost:8000/ai-employee/jira/{employee_id}/process \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Users cannot login using Google OAuth",
    "project_key": "BACKEND",
    "workspace_id": "your-workspace-uuid"
  }'
```

**Expected Response:**
```json
{
  "success": true,
  "communication": "✅ I've created a Jira ticket: **BACKEND-123** - Users cannot login using Google OAuth\n\n📋 **Details:**\n- Type: Bug\n- Priority: High\n- URL: https://your-domain.atlassian.net/browse/BACKEND-123\n\nI've documented this issue and it's ready for the team to address.",
  "action": "created",
  "issue_key": "BACKEND-123",
  "issue_url": "https://your-domain.atlassian.net/browse/BACKEND-123",
  "tool_used": "jira.create_issue",
  "reasoning": "Detected create intent - user reported a login bug with Google OAuth",
  "confidence": 0.95
}
```

**What AI Did:**
1. ✅ Detected "bug" intent from "cannot login"
2. ✅ Set priority=High (login issues are critical)
3. ✅ Set issue_type=Bug (error scenario)
4. ✅ Stored issue_key="BACKEND-123" in memory

### Test Scenario 2: Assign with Reference ("it")

**Request (immediately after Scenario 1):**
```bash
curl -X POST http://localhost:8000/ai-employee/jira/{employee_id}/process \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Assign it to Rahul",
    "project_key": "BACKEND",
    "workspace_id": "your-workspace-uuid"
  }'
```

**Expected Response:**
```json
{
  "success": true,
  "communication": "👤 Assigned issue **BACKEND-123** to **Rahul**\n\nRahul will be notified and can start working on this immediately.",
  "action": "assigned",
  "issue_key": "BACKEND-123",
  "tool_used": "jira.assign_issue",
  "reasoning": "Detected assign intent with pronoun reference 'it' - resolved to last created issue BACKEND-123",
  "confidence": 0.98
}
```

**What AI Did:**
1. ✅ Resolved "it" → "BACKEND-123" (from memory)
2. ✅ Extracted assignee name "Rahul"
3. ✅ Selected jira.assign_issue tool
4. ✅ Stored assignee="Rahul" in memory

### Test Scenario 3: Update with Reference

**Request (after Scenario 1 or 2):**
```bash
curl -X POST http://localhost:8000/ai-employee/jira/{employee_id}/process \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Update description to include OAuth redirect URL mismatch error",
    "project_key": "BACKEND",
    "workspace_id": "your-workspace-uuid"
  }'
```

**Expected Response:**
```json
{
  "success": true,
  "communication": "✏️ Updated issue **BACKEND-123** successfully\n\nChanges made:\n- Added OAuth redirect URL mismatch error details to description\n\nThe ticket now has the complete error context.",
  "action": "updated",
  "issue_key": "BACKEND-123",
  "tool_used": "jira.update_issue",
  "reasoning": "Detected update intent - user wants to add error details to the last issue",
  "confidence": 0.92
}
```

**What AI Did:**
1. ✅ Inferred issue from context (implicit "it")
2. ✅ Extracted update: description += "OAuth redirect URL mismatch error"
3. ✅ Selected jira.update_issue tool
4. ✅ Updated memory with new information

### Test Scenario 4: Create Task with Priority

**Request:**
```bash
curl -X POST http://localhost:8000/ai-employee/jira/{employee_id}/process \
  -H "Content-Type: application/json" \
  -d '{
    "message": "URGENT: Add rate limiting to login endpoint",
    "project_key": "BACKEND",
    "workspace_id": "your-workspace-uuid"
  }'
```

**Expected Response:**
```json
{
  "success": true,
  "communication": "✅ I've created a Jira ticket: **BACKEND-124** - Add rate limiting to login endpoint\n\n📋 **Details:**\n- Type: Task\n- Priority: Highest (marked urgent)\n- URL: https://your-domain.atlassian.net/browse/BACKEND-124",
  "action": "created",
  "issue_key": "BACKEND-124",
  "tool_used": "jira.create_issue",
  "reasoning": "Detected create intent with URGENT keyword - escalated priority to Highest",
  "confidence": 0.96
}
```

**What AI Did:**
1. ✅ Detected "URGENT" → priority=Highest
2. ✅ Detected task (not bug/error keywords)
3. ✅ Stored new issue_key="BACKEND-124"

### Test Scenario 5: Multi-Turn Conversation

**Turn 1:**
```bash
curl -X POST http://localhost:8000/ai-employee/jira/{employee_id}/process \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Database connection pooling is causing timeout issues in production",
    "project_key": "BACKEND",
    "workspace_id": "your-workspace-uuid"
  }'
```

**Turn 2 (Assign):**
```bash
curl -X POST http://localhost:8000/ai-employee/jira/{employee_id}/process \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Assign it to Sarah",
    "project_key": "BACKEND",
    "workspace_id": "your-workspace-uuid"
  }'
```

**Turn 3 (Update Priority):**
```bash
curl -X POST http://localhost:8000/ai-employee/jira/{employee_id}/process \
  -H "Content-Type: application/json" \
  -d '{
    "message": "This is critical, update priority",
    "project_key": "BACKEND",
    "workspace_id": "your-workspace-uuid"
  }'
```

**What AI Remembered:**
- Turn 1: Created BACKEND-125, stored in memory
- Turn 2: Resolved "it" → BACKEND-125, assigned Sarah
- Turn 3: Resolved "this" → BACKEND-125, updated priority=Highest

## 🔍 Debugging & Verification

### View Conversation Context
```bash
# TODO: Implement GET endpoint
curl http://localhost:8000/ai-employee/jira/{employee_id}/context
```

**Expected Response:**
```json
{
  "employee_id": "...",
  "memory_enabled": true,
  "last_issue": {
    "id": "BACKEND-123",
    "summary": "Users cannot login using Google OAuth",
    "created_at": "2024-02-10T10:30:00Z"
  },
  "recent_messages": [
    {"role": "user", "content": "Users cannot login...", "timestamp": "..."},
    {"role": "assistant", "content": "✅ I've created...", "timestamp": "..."},
    {"role": "user", "content": "Assign it to Rahul", "timestamp": "..."},
    {"role": "assistant", "content": "👤 Assigned...", "timestamp": "..."}
  ]
}
```

### Check Backend Logs
```bash
# View recent logs
tail -f /path/to/backend.log | grep -i "jira\|llm\|memory"
```

**Look for:**
- ✅ LLM tool selection logs
- ✅ Conversation memory operations
- ✅ Tool execution traces
- ❌ OpenAI API errors (if key missing)

### Test Fallback (No OpenAI)
```bash
# Remove API key to test fallback
unset OPENAI_API_KEY

# Make request - should use rule-based logic
curl -X POST http://localhost:8000/ai-employee/jira/{employee_id}/process \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Create a bug for login failure",
    "project_key": "BACKEND",
    "workspace_id": "your-workspace-uuid"
  }'
```

**Expected:**
- Still works (fallback to rule-based)
- Lower confidence score (~0.70-0.80)
- Less sophisticated reasoning

## 📊 LLM Selection Prompt (What AI Sees)

```
You are an AI employee managing Jira tickets.

Available tools:
- jira.create_issue: Create a new Jira issue (bug, task, story)
- jira.update_issue: Update an existing issue's fields
- jira.assign_issue: Assign an issue to a team member

Current context:
- Last issue: BACKEND-123 (Users cannot login using Google OAuth)
- Project: BACKEND
- Conversation history:
  * User: "Users cannot login using Google OAuth"
  * Assistant: "✅ I've created a Jira ticket: BACKEND-123..."

New user query: "Assign it to Rahul"

Rules to follow:
1. If user says "it", "that", "this issue" → use last_issue from context
2. If "urgent", "critical", "ASAP" → priority should be "Highest" or "High"
3. If "bug", "error", "broken", "cannot", "doesn't work" → issue_type should be "Bug"
4. Otherwise for new work → issue_type should be "Task"
5. Extract person names for assign actions
6. Be specific with issue keys when updating/assigning

Return ONLY valid JSON:
{
  "tool": "jira.assign_issue",
  "params": {
    "issue_key": "BACKEND-123",
    "assignee": "Rahul"
  },
  "reasoning": "Detected assign intent with pronoun reference 'it'",
  "confidence": 0.95
}
```

## ✅ Validation Checklist

After testing, verify:

- [ ] **LLM Integration**
  - [ ] OpenAI API key is set
  - [ ] GPT-4 model is being used
  - [ ] Tool selection is accurate (>90% confidence)
  - [ ] Fallback works when LLM unavailable

- [ ] **Conversation Memory**
  - [ ] "it" reference resolves correctly
  - [ ] Last issue is tracked across requests
  - [ ] Assignee information is stored
  - [ ] History tracks messages

- [ ] **Tool Execution**
  - [ ] create_issue actually creates in Jira
  - [ ] update_issue modifies correct fields
  - [ ] assign_issue sets assignee
  - [ ] Natural language responses are generated

- [ ] **Context Awareness**
  - [ ] Multi-turn conversations work
  - [ ] Implicit references work ("Update priority" without saying issue key)
  - [ ] AI remembers previous actions

- [ ] **Error Handling**
  - [ ] Invalid Jira credentials → clear error
  - [ ] Missing issue reference → "No issue found in context"
  - [ ] LLM failure → falls back to rules
  - [ ] Network errors → graceful messaging

## 🚀 Next Steps

### 1. Frontend Integration
- Show AI reasoning and confidence
- Display conversation context
- Add "Reset Context" button
- Show tool selection process

### 2. Context Viewer Endpoint
- GET /ai-employee/jira/{id}/context
- View memory state
- Clear conversation history

### 3. Enhanced Memory
- Store in database (currently in-memory)
- Persist across sessions
- Multi-user support
- Workspace isolation

### 4. Additional Tools
- search_issues
- add_comment
- transition_status
- link_issues

### 5. Replicate Pattern
- Slack AI Employee (same intelligence stack)
- Gmail AI Employee
- Notion AI Employee
- Salesforce AI Employee

## 🎯 Success Metrics

**Intelligence Validation:**
- Tool selection accuracy: >90%
- Reference resolution rate: 100% (when entity exists)
- Natural language quality: Human-like
- Context retention: 20+ messages

**User Experience:**
- "Assign it to X" works naturally ✅
- "Update priority" without repeating issue key ✅
- Multi-turn conversations feel fluid ✅
- Responses are helpful and contextual ✅

**Technical Achievement:**
- Real LLM integration (not mocks) ✅
- Conversation memory system ✅
- Context-aware decision making ✅
- Fallback robustness ✅

---

**Built:** Phase 13 - Intelligent AI Employee System  
**Date:** 2024-02-10  
**Status:** Ready for Testing  
**Architecture:** LLM-powered with conversation memory  
