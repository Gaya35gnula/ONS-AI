# Employee Builder UI Contract

The Employee Builder UI is configuration-only in V2.5.

It must not expose execution, autonomy, or intelligence controls.

Its purpose is clarity, not power.

## Day 7 scope — Knowledge · Tools · Autonomy

### Knowledge tab
- Displays every attached knowledge source with type, version, and priority so reviewers know exactly what the employee can reference.
- Shows a mandatory banner reminding teams that missing context results in human escalation instead of hallucinations.
- Attaching a source calls `POST /employees/{id}/knowledge` and removing one calls the new `DELETE /employees/{id}/knowledge/{knowledge_id}` endpoint—both operations remain declarative.

### Tools tab
- Renders a permission matrix grouped by tool with visible risk labels, enabled toggles, approval toggles, and per-operation rate limits.
- Persisting changes uses `POST /employees/{id}/tool-skills`, but execution stays locked; the footer notice reiterates that runtime still requires approvals.
- Disabling approvals on high-risk operations forces a confirmation modal with the prescribed copy before storing policy.

### Autonomy tab
- Presents the stored autonomy policy (mode, action window, artifact requirement) as documentation, not power.
- Provides a conservative form that writes to `POST /employees/{id}/autonomy-policy` so teams can set modes like `ask_on_risk` while runtime behavior remains frozen.
- Highlights whenever the stored mode differs from `always_ask`, signaling that higher autonomy is defined but inactive in V2.5.

These tabs let enterprises answer “What does this employee know, what can it attempt, and what policy is on file?” without changing execution pathways.
