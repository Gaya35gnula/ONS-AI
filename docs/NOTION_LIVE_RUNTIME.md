# Notion Live Runtime Validation (No Mocks)

Use this guide to validate Notion runtime behavior with real Notion OAuth tokens.

## Required environment variables

- `NOTION_LIVE_ACCESS_TOKEN`

Optional (recommended):

- `NOTION_LIVE_REFRESH_TOKEN`

Optional read/write variables:

- `NOTION_TEST_PAGE_ID` (for `get_page` test path)
- `NOTION_LIVE_WRITE=1`
- `NOTION_TEST_PARENT_PAGE_ID` (for `create_page`)

## Run live pytest suite

```bash
python3 -m pytest backend/tests/test_notion_live_runtime.py -q
```

Notes:

- Tests auto-skip when required live env vars are missing.
- Write action is opt-in with `NOTION_LIVE_WRITE=1`.
- Test payload assertions ensure tokens are not leaked in result payloads.

## Run smoke script

```bash
python3 backend/scripts/notion_live_smoke.py
```

The script performs:

1. `test_connection_v2`
2. `search`
3. Optional `get_page` when `NOTION_TEST_PAGE_ID` is set
4. Optional `create_page` in write mode
