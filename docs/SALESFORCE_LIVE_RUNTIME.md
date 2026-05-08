# Salesforce Live Runtime Validation (No Mocks)

Use this guide to validate Salesforce runtime behavior with real Salesforce OAuth tokens.

## Required environment variables

- `SALESFORCE_LIVE_ACCESS_TOKEN`
- `SALESFORCE_LIVE_INSTANCE_URL` (example: `https://your-domain.my.salesforce.com`)

Optional (recommended):

- `SALESFORCE_LIVE_REFRESH_TOKEN`

Optional read/write variables:

- `SALESFORCE_LIVE_WRITE=1` (enables `create_task`)

## Run live pytest suite

```bash
python3 -m pytest backend/tests/test_salesforce_live_runtime.py -q
```

Notes:

- Tests auto-skip when required live env vars are missing.
- Write action is opt-in with `SALESFORCE_LIVE_WRITE=1`.
- Test payload assertions ensure tokens are not leaked in result payloads.

## Run smoke script

```bash
python3 backend/scripts/salesforce_live_smoke.py
```

The script performs:

1. `test_connection_v2`
2. `search_leads`
3. `list_opportunities`
4. Optional `create_task` in write mode
