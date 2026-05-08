# Tool Connection Architecture (Workspace-Centered)

Status: Official architecture concept after auth + workspace isolation (15 March 2026)

This document defines how external tools are connected and safely used by AI employees.

## Principle

Tool access is granted through **workspace connectors** and **employee-scoped permissions**.

AI employees must never have raw, unlimited direct access to external systems.

## Product flow (company view)

1. Workspace opens Tools page
2. Choose tool from catalog
3. Connect account (OAuth/API key/credentials)
4. Grant scopes and validate connection
5. Save workspace connection
6. Assign tool to selected employees
7. Configure operation-level skills, limits, and approval requirements

## Three-layer access model

### Layer 1 — Workspace tool connection
The company connects each tool once at workspace level.

Examples:
- Workspace A connected Jira and SQL
- Workspace B connected Teams and Notion

### Layer 2 — Employee tool assignment
Only selected employees are assigned that tool.

Examples:
- Finance Analyst AI → SQL
- Project Manager AI → Jira
- Meeting Assistant AI → Teams

### Layer 3 — Employee tool skills (operation permissions)
Each employee-tool pair is constrained at operation level.

Examples:
- Jira: create_issue ✅, add_comment ✅, delete_project ❌
- SQL: run_analytics ✅, drop_table ❌

## Connector contract requirements

Every connector must define:
- Authentication method
- Supported permission scopes
- Supported operations
- Input/output validation rules
- Error mapping and failure handling
- Logging/audit surface

## Data model architecture

### 1) Tool catalog
Purpose: supported tool inventory and operation metadata.

Current model coverage:
- `tool_registry`
- `tool_operations`

### 2) Workspace tool connections
Purpose: which workspace connected which tool and current status.

Current model coverage:
- `tool_connections`

### 3) Tool secrets vault
Purpose: securely store tokens/keys/credentials per connection.

Current model coverage:
- `tool_secrets` (encrypted values)

### 4) Employee tool assignments
Purpose: which employee is allowed to use which tool.

Current model coverage:
- `employee_tool_assignments`

### 5) Employee tool skills
Purpose: operation-level allow/deny + approval override + daily limits.

Current model coverage:
- `employee_tool_skills`

### 6) Tool execution and approval logs
Purpose: audit every tool call, result, failure, and decision.

Current model coverage:
- `tool_execution_logs`
- `tool_approval_requests`

## Runtime execution pattern (authoritative)

For each requested tool action:
1. Resolve workspace + tenant access
2. Resolve employee access
3. Validate tool assignment
4. Validate operation skill and policy
5. Load active workspace connection
6. Decrypt secrets securely in runtime only
7. Execute connector operation through validated adapter
8. Trigger approval flow if policy requires
9. Persist execution/approval logs
10. Return structured result (or structured failure)

## API surface (currently implemented)

Standardized connector API is under `/api/tools`:
- Registry + operations discovery
- Connect start/callback
- Connection list/test/revoke
- Execute
- Executions list
- Approvals list + decision

Reference: `backend/docs/connector_framework_api.md`

## UI architecture requirements

### Workspace Tools page
Each tool card should show:
- Connection state (connected/pending/revoked/not connected)
- Scope/permission status
- Connect/reconnect action
- Test connection action
- Assign employee action

### Employee profile page
For each assigned tool show:
- Allowed operations
- Approval required behavior
- Limits (e.g., max actions/day)

## Connector rollout order

### First-wave connectors
1. SQL (read-safe analytics operations)
2. Jira
3. Notion or Google Drive
4. Slack or Teams (basic operations)

### Later-wave connectors
- Salesforce
- HubSpot
- Zendesk
- ERP/O9 systems
- Calendar/email systems
- Meeting automation extensions

## Safety rules (non-negotiable)

- No unrestricted connector passthrough.
- No employee-level direct credential handling.
- No operation without assignment + skill check.
- Risky operations require explicit approval path.
- Every connector action must produce logs.
- Secrets must remain encrypted at rest and redacted in payload/log outputs.

## Current implementation alignment

Already implemented in backend:
- Workspace-scoped connector lifecycle + execution services
- `/api/tools` standardized routes
- Tenant checks for workspace/employee/approval access
- Connection + secret persistence models
- Execution + approval logging
- Employee operation-skill policy checks

Planned improvements (next increments):
- UI parity for full Tools page controls (test/reconnect/assign flow clarity)
- Scope visibility and policy UX improvements
- Connector-specific operation templates and stricter schema validation UX
- Connector-by-connector hardening and playbooks

## One-line architecture statement

A company connects tools in workspace Tools, and AI employees use those tools only through workspace connectors + employee assignment + operation-level policy checks + logged execution wrappers.
