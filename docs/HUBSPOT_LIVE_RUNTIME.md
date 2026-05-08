# HubSpot Live Runtime Validation (No Mocks)

Use this guide to validate HubSpot runtime behavior with real HubSpot OAuth tokens.

## Required environment variables

- `HUBSPOT_LIVE_ACCESS_TOKEN`

Optional (recommended):

- `HUBSPOT_LIVE_REFRESH_TOKEN`

Optional read/write variables:

- `HUBSPOT_LIVE_WRITE=1`
- `HUBSPOT_TEST_CONTACT_ID` (optional association target for note)
- `HUBSPOT_TEST_DEAL_ID` (optional association target for note)
- `HUBSPOT_TEST_COMPANY_ID` (optional association target for note)

## Run live pytest suite

```bash
python3 -m pytest backend/tests/test_hubspot_live_runtime.py -q
```

Notes:

- Tests auto-skip when required live env vars are missing.
- Write action is opt-in with `HUBSPOT_LIVE_WRITE=1`.
- Test payload assertions ensure tokens are not leaked in result payloads.

## Run smoke script

```bash
python3 backend/scripts/hubspot_live_smoke.py
```

The script performs:

1. `test_connection_v2`
2. `search_contacts`
3. `list_deals`
4. Optional `create_note` in write mode
