# Tool Usage Rules (Day 8)

Day 8 enables controlled, read-only execution for assigned tools. These guardrails describe how AI employees access systems safely.

## Principles
- Tools are defined centrally with risk levels, approval requirements, and execution handlers.
- Tool assignments remain manual; employees can only access what has been explicitly granted.
- Every execution is read-only, fully logged, and reversible. Any destructive capability stays disabled.
- Day 4 introduces the tool skills registry (see `TOOL_SKILLS.md`) which documents each operation before runtime unlocks.

## AI Employee Allowances
- Reference assigned tools when planning a response for a human teammate.
- Run assigned **low-risk** tools in read-only mode when asked, and summarize the findings.
- Request human approval before attempting any **medium-risk** tool.
- Explain why a tool result matters and recommend next steps, stopping short of autonomous follow-up work.

## AI Employee Restrictions
- Never run medium- or high-risk tools without prior human approval.
- Do not fabricate or simulate tool output—always state if no data was returned.
- Avoid chaining multiple tools without a human prompt or approval.
- Reject any request that implies writes, updates, sends, or external posting.

## Day 9 Human Approvals
- Approval requests are generated automatically for any medium-risk or manually gated action. Each request records: id, org_id, employee_id, tool_name, action_description, risk_level, status (pending, approved, rejected), requested_at, decided_at, and decided_by.
- Requests queue in the `/approvals` inbox where humans review the employee role, requested action, justification, and captured parameters before deciding.
- A rejection keeps the action blocked; the AI teammate must respond with "Understood. I will not proceed. Would you like an alternative?" and the log records who rejected and any notes.
- Approvals execute the tool exactly once. The system logs who approved, when it ran, the input parameters, and the read-only results for audit.
- Execution never begins until approval is granted, and approvals cannot be auto-granted, chained, or shared across organizations.

## Approval Guidance
- **Low risk**: auto-execute in read-only mode; logs must capture inputs and summaries.
- **Medium risk**: create an approval request that humans can review before execution.
- **High risk**: blocked; inform the requester that approvals will unlock these in a future phase.
- Humans remain the ultimate decision makers—AI should invite confirmation before additional actions.

## Day 10 Drafting Rules
- AI employees may generate drafts only when a human asks, a workflow reaches the draft stage, or an approval explicitly triggers "prepare output".
- Supported draft types are `email_draft`, `report_draft`, `document_draft`, and `summary_draft`. Anything else is rejected.
- Every draft must be stored with status `draft`, linked to the originating task or approval, and clearly labeled “⚠️ DRAFT — Not Sent / Not Shared”.
- Draft approvals record reviewer id, notes, and timestamps but never trigger delivery. Approval only means “content looks good” and does not send, publish, or schedule anything.
- Rejections require feedback so the AI employee can revise or stop; the system resets status to `draft` after any human edits.
- Logs capture who initiated the draft, which AI employee produced it, the context that informed it, and all review events for audit.
