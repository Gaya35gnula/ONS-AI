# AI Workforce Platform — Official Product Blueprint

Status: Draft for alignment (15 March 2026)

This blueprint defines the product as a workspace-centered operating system for AI employees, not a chat app.

## Product thesis

We are building a system where companies can **hire, train, deploy, and manage AI employees** inside an isolated company workspace.

## What “employee-like” means

An AI employee is not just Q&A. It must have:
- Role identity
- Goals and assigned work
- Memory and continuity
- Company knowledge access
- Tool access with permission boundaries
- Approval-aware execution
- Artifact/output history
- Auditable logs

## Workspace operating system model

Each company gets one workspace where it manages:
- Employees
- Teams (current + future organizational structures)
- Knowledge
- Tools and connectors
- Workflows and triggers
- Meetings
- Outputs/artifacts
- Logs/audit history

## Core objects

### 1) Workspace
Company-isolated environment with org and workspace tenancy boundaries.

### 2) AI Employee
Each employee profile should include:
- Name
- Title/role
- Department
- Instructions
- Permissions
- Allowed tools
- Assigned knowledge
- Autonomy level
- Reporting structure (future)

### 3) Training (product meaning)
Training is configuration, not model fine-tuning:
- SOPs/documents/examples
- Connected tools
- Boundaries and guardrails
- Approval rules
- Writing style/decision style

**Formula:** training = knowledge + tools + behavior + permissions

### 4) Work assignment
Employees receive work via:
- Commands
- Tasks
- Workflows
- Triggers
- Recurring responsibilities

### 5) Execution visibility
Every run must show:
- Current state
- Task/step context
- Tools used
- Knowledge/context referenced
- Output generated
- Approval state
- Failure reason (if any)

## Standard execution loop (authoritative)

Every employee run follows:

1. Receive goal/command
2. Understand task
3. Make plan
4. Check permissions/policy
5. Retrieve relevant knowledge
6. Use approved tools
7. Generate draft/action/result
8. Request approval if required
9. Execute or save output
10. Log everything
11. Store memory for future continuity

## Work classes

### A) Knowledge work
Summaries, analysis, drafting, internal answers, strategy prep.

### B) Tool work
Controlled operations against systems (e.g., Jira/CRM/SQL), with permission and approval checks.

### C) Workflow work
Repeatable SOP flows driven by triggers and task runners.

### D) Collaborative work (advanced)
Multi-employee delegation, subtask orchestration, and output merge.

## Data access layers

1. **Uploaded knowledge**: docs, SOPs, files (chunk + embed + retrieve)
2. **Structured systems**: SQL/ERP/CRM/analytics (controlled query/action surfaces)
3. **Live work systems**: Jira/Slack/Teams/Notion/email/calendar (connector actions + events)
4. **Memory/artifacts**: prior tasks, drafts, decisions, notes, reports, logs

## Backend architecture layers

1. Identity layer (auth + org membership)
2. Workspace layer (tenant isolation)
3. Employee layer (roles, policies, status)
4. Knowledge layer (RAG + memory)
5. Tool layer (connectors, permissions, approvals)
6. Execution layer (tasks, plans, workflows, orchestration, logs)
7. Output layer (drafts, reports, artifacts, history)

## UI product shape (digital office)

### Dashboard
- Employee overview
- Active work
- Pending approvals
- Recent outputs
- Quick-create employee

### Employees
- Employee cards/profiles with role, status, tools, knowledge, recent tasks

### Employee Workspace (core)
- Command/chat panel
- Task history
- Outputs/artifacts
- Assigned knowledge/tools
- Activity logs
- Employee settings

### Knowledge
- Upload/manage sources
- Assign to employees

### Tools
- Connect systems
- Assign permissions
- Monitor use

### Tasks/Workflows
- Current and queued work
- Recurring flows
- Approval gates

### Logs/Artifacts
- End-to-end traceability and review

## Build order (official)

### Phase 1 — Foundation
- Authentication
- Organization/workspace isolation

### Phase 2 — Core employee operating loop
- Create employee
- Assign knowledge/tools
- Send work
- Execute with policy checks
- Persist outputs + logs

### Phase 3 — Manager controls
- Approvals
- Policies
- Monitoring
- Memory controls

### Phase 4 — Advanced behavior
- Workflow depth
- Collaboration/delegation
- Meetings
- Deeper connectors
- Higher autonomy controls (guarded)

## Positioning statement

Do not position as “chat with AI.”
Position as:

**Hire, train, deploy, and manage AI employees inside a company workspace.**

## Acceptance criteria for this blueprint

This blueprint is considered adopted when:
- New feature work references this document first.
- Roadmap items map to one or more sections above.
- API/UI decisions preserve the execution loop and approval/logging guarantees.
- Any deviations are captured as explicit amendments in this file.

## Related architecture specs

- Tool connector architecture: `docs/TOOL_CONNECTION_ARCHITECTURE.md`
- Connector API reference: `backend/docs/connector_framework_api.md`
