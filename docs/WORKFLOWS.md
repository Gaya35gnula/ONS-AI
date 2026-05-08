# Workflow Playbooks (Day 11)

Day 11 introduces linear workflows that mirror how teammates collaborate: each step is explicit, logged, and requires human confirmation where risk appears. Workflows are standard operating procedures (SOPs) that AI employees follow when a human triggers them.

## Allowed Step Types

Workflows are composed of **ordered steps**. V1 supports exactly five step types:

1. **THINK** – Analyze context, summarize findings, or propose the next action. Produces an explanation only.
2. **ASK** – Pause and request human clarification, approval, or additional input. Execution stops until a human responds.
3. **TOOL** – Execute an assigned tool in read-only mode. Medium-risk tools still require prior approval (Day 8–9 rules).
4. **DRAFT** – Produce a draft artifact that remains clearly labeled “⚠️ DRAFT — Not Sent / Not Shared” and follows Day 10 guardrails.
5. **STOP** – Terminate the workflow. No further steps run.

No other step types are permitted. Steps execute sequentially and may not be skipped, merged, or inserted dynamically.

## Workflow Definition

Each workflow belongs to one AI employee and one organization. Stored fields:

- `id`
- `org_id`
- `employee_id`
- `name`
- `description`
- `steps` (ordered array of validated step definitions)
- `status` (`enabled` or `disabled`)
- `created_at`

Workflows are authored by administrators. Creating or updating a workflow never triggers execution.

## Execution Rules

- Workflows run only when a human explicitly launches them.
- Steps are processed one at a time in their defined order.
- Every step logs its input, output, timestamp, and any linked approval or draft metadata.
- **ASK** steps halt execution until a human resolves the question or approval.
- **TOOL** steps reuse Day 8–9 approval gating and log results.
- **DRAFT** steps reuse Day 10 drafting rules; drafts remain pending review.
- **STOP** marks the run complete and prevents additional processing.
- Workflows never loop, branch, or call other workflows in V1.

## Human-in-the-Loop Expectations

AI employees must:

- Announce the active step and explain its purpose.
- Request explicit confirmation when human input is required.
- Wait for approvals or clarifications before continuing.

They must not bypass steps, invent new ones, or re-run completed steps automatically.

## Logging Requirements

For every execution step record:

- `workflow_id`
- `step_index` and `step_type`
- Input payload (context supplied to the step)
- Output payload (AI reasoning, tool result summary, draft metadata, etc.)
- Timestamp of completion
- Approval references (if an approval was requested or granted)

The full trace enables audits, demos, and troubleshooting.

## Safety Boundaries

- No autonomous loops or background scheduling.
- No self-modifying workflows or dynamic code execution.
- No cross-employee delegation.
- Disabled workflows cannot be launched.

Day 11 is successful when workflows execute linearly, pause for humans where required, produce drafts safely, and leave an end-to-end log of every action.