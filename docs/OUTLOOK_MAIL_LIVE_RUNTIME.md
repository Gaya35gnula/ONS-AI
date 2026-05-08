# Outlook Mail Live Runtime Validation (No Mocks)

Use this guide to validate Outlook Mail runtime behavior with real Microsoft Graph OAuth tokens.

## Required environment variables

- `OUTLOOK_LIVE_ACCESS_TOKEN`

Optional (recommended):

- `OUTLOOK_LIVE_REFRESH_TOKEN`

Optional read/write variables:

- `OUTLOOK_TEST_MESSAGE_ID` (for `get_message` test path)
- `OUTLOOK_LIVE_WRITE=1`
- `OUTLOOK_TEST_RECIPIENT` (for `create_draft`)

## Run live pytest suite

```bash
python3 -m pytest backend/tests/test_outlook_mail_live_runtime.py -q
```

Notes:

- Tests auto-skip when required live env vars are missing.
- Write action is opt-in with `OUTLOOK_LIVE_WRITE=1`.
- Test payload assertions ensure tokens are not leaked in result payloads.

## Run smoke script

```bash
python3 backend/scripts/outlook_mail_live_smoke.py
```

The script performs:

1. `test_connection_v2`
2. `list_messages`
3. `search_messages`
4. Optional `create_draft` in write mode
