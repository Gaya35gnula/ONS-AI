# Confluence Live Runtime Validation (No Mocks)

Use this guide to validate Confluence runtime behavior with real Atlassian OAuth tokens.

## Required environment variables

- `CONFLUENCE_LIVE_ACCESS_TOKEN`
- `CONFLUENCE_LIVE_CLOUD_ID`

Optional (recommended):

- `CONFLUENCE_LIVE_REFRESH_TOKEN`
- `CONFLUENCE_LIVE_SITE_URL`

Optional read/write variables:

- `CONFLUENCE_TEST_PAGE_ID` (for `get_page` test path)
- `CONFLUENCE_LIVE_WRITE=1`
- `CONFLUENCE_TEST_SPACE_KEY` (for `create_page`)
- `CONFLUENCE_TEST_PARENT_PAGE_ID` (optional parent for create)

## Run live pytest suite

```bash
python3 -m pytest backend/tests/test_confluence_live_runtime.py -q
```

Notes:

- Tests auto-skip when required live env vars are missing.
- Write action is opt-in with `CONFLUENCE_LIVE_WRITE=1`.
- Test payload assertions ensure tokens are not leaked in result payloads.

## Run smoke script

```bash
python3 backend/scripts/confluence_live_smoke.py
```

The script performs:

1. `test_connection_v2`
2. `list_spaces`
3. `search_pages`
4. Optional `create_page` in write mode
