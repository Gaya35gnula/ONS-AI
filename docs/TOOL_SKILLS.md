# Tool Skills Registry (Day 4)

Day 4 introduces definition-only records for tool operations and the employee skill matrix. These entries do **not** enable autonomy—they memorialize what has been reviewed, who may touch it, and the approvals required before any runtime execution.

## Why this exists
- Capture the exact operations a tool exposes (read-only vs. irreversible).
- Document per-employee allowances, overrides, and daily action ceilings.
- Preserve a paper trail for finance, compliance, and SOC 2 reviews.
- Keep V2.5 in a "definition only" posture while UI surfaces the permissions.

## Data model
### `tool_operations`
| Field | Description |
| --- | --- |
| `operation_name` | Unique per tool; human-readable slug (ex: `create_invoice`). |
| `description` | Plain-language summary of what the operation would do. |
| `risk_level` | `low`, `medium`, or `high`; aligns with TOOL_RULES risk handling. |
| `requires_approval_default` | Whether humans must approve before any attempt. |
| `is_read_only` | True when the action never mutates external systems. |
| `is_reversible` | Whether humans can roll back the effect if something goes wrong. |

### `employee_tool_skills`
| Field | Description |
| --- | --- |
| `enabled` | Explicit toggle; `false` means the employee cannot even request the action. |
| `approval_required_override` | Optional override (`true`, `false`, or `null` to inherit from the operation). |
| `max_actions_per_day` | Optional ceiling to limit human workload on reviews. |
| `notes` | Rationale or business justification for the toggle/override. |

> Effective approval logic: `override ?? requires_approval_default`. Execution services may read this later, but no automation ships in V2.5.

## Default operations: AccountingSystem
The `seed_tool_operations.py` script provisions six canonical operations for the `AccountingSystem` tool:

| Operation | Risk | Notes |
| --- | --- | --- |
| `read_transactions` | Low | Read-only ledger export, reversible with a refresh. |
| `view_reports` | Low | Generates balance sheet / P&L views. |
| `create_invoice` | Medium | Draft only; still requires human approval before sending. |
| `update_invoice` | Medium | Mutates pending invoices; needs approval. |
| `issue_refund` | High | Irreversible credit back to customers. |
| `delete_invoice` | High | Hard-delete of invoice records; considered irreversible. |

## API surfaces (read/write only)
- `GET /tools/{tool_id}/operations` → Reference list for admins.
- `GET /employees/{employee_id}/tool-skills` → UI matrix with approval badges.
- `POST /employees/{employee_id}/tool-skills` → Toggle/annotate a single operation.

No runtime actuator was added. Requests simply persist policy decisions so humans can audit them later.

## UI guidance
The Employee detail page now includes a **Tool Permissions** card:
- Displays a warning banner: "Definition-only. Enabling an operation still requires human approvals."
- Shows risk badges, approval expectations, and reversibility/read-only hints.
- Provides enable/disable switches that call the new POST endpoint.

This keeps Day 4 aligned with the governance story from Day 1–3 while ensuring every operation is explicitly justified.
