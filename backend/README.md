# Backend API Quick Examples

- Connector framework API reference: `backend/docs/connector_framework_api.md`

## Create Employee with Training Profile

Use `POST /employees` to create an employee and attach training in one call.

### Request

```json
{
  "workspace_id": "ce4e08ec-4207-415a-b01d-331b0e7b7bbf",
  "name": "Finance Analyst AI",
  "training_profile_id": "37715ca1-0356-4fb6-9bb9-897d53b24516"
}
```

### cURL

```bash
curl -X POST http://localhost:8000/employees \
  -H "Content-Type: application/json" \
  -d '{
    "workspace_id": "ce4e08ec-4207-415a-b01d-331b0e7b7bbf",
    "name": "Finance Analyst AI",
    "training_profile_id": "37715ca1-0356-4fb6-9bb9-897d53b24516"
  }'
```

### Response (example)

```json
{
  "id": "39dcaa13-2edc-455c-ac33-8f2f3e87db28",
  "org_id": "00000000-0000-0000-0000-000000000000",
  "workspace_id": "ce4e08ec-4207-415a-b01d-331b0e7b7bbf",
  "name": "Finance Analyst AI",
  "role": "Finance Analyst",
  "system_prompt": "You are a Finance Analyst working for a company...",
  "training_profile_id": "37715ca1-0356-4fb6-9bb9-897d53b24516",
  "status": "active",
  "runtime_state": "idle",
  "killed": false,
  "role_template_id": null,
  "last_action_at": null,
  "current_focus": null,
  "permissions": {},
  "tools": [],
  "created_at": "2026-03-12T00:00:00.000000",
  "health_summary": {
    "actions": 0,
    "waits": 0,
    "failures": 0
  }
}
```

### Validation behavior

- Returns `404` with `"Training profile not found"` if `training_profile_id` does not exist.
- If `role` is omitted, role is inferred from the linked training profile.
- If `workspace_id` is provided, it must match the training profile workspace.
