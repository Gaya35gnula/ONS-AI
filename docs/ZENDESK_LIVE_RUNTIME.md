# Zendesk Live Runtime Validation (No Mocks)

Use this guide to validate Zendesk runtime behavior with real Zendesk OAuth tokens.

## Required environment variables

- `ZENDESK_LIVE_ACCESS_TOKEN`
- One of:
  - `ZENDESK_LIVE_BASE_URL` (example: `https://your-subdomain.zendesk.com`)
  - `ZENDESK_LIVE_SUBDOMAIN` (example: `your-subdomain`)

Optional (recommended):

- `ZENDESK_LIVE_REFRESH_TOKEN`

Optional read/write variables:

- `ZENDESK_TEST_TICKET_ID` (for `get_ticket` test path)
- `ZENDESK_LIVE_WRITE=1`
- `ZENDESK_TEST_REQUESTER_EMAIL` (for `create_ticket`)

## Run live pytest suite

```bash
python3 -m pytest backend/tests/test_zendesk_live_runtime.py -q
```

Notes:

- Tests auto-skip when required live env vars are missing.
- Write action is opt-in with `ZENDESK_LIVE_WRITE=1`.
- Test payload assertions ensure tokens are not leaked in result payloads.

## Run smoke script

```bash
python3 backend/scripts/zendesk_live_smoke.py
```

The script performs:

1. `test_connection_v2`
2. `search_tickets`
3. `list_views`
4. Optional `create_ticket` in write mode
