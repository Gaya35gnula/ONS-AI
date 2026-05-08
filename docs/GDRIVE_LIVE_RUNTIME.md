# Google Drive Live Runtime Validation (No Mocks)

Use this guide to validate Google Drive connector runtime behavior with real Google OAuth credentials.

## Required environment variables

- `GDRIVE_LIVE_ACCESS_TOKEN`

Optional:

- `GDRIVE_LIVE_REFRESH_TOKEN`
- `GDRIVE_LIVE_SEARCH_QUERY` (default: `doc`)
- `GDRIVE_TEST_FILE_ID` (for metadata validation)

For OAuth start/callback in the API:

- `GDRIVE_CLIENT_ID`
- `GDRIVE_CLIENT_SECRET`
- `GDRIVE_REDIRECT_URI` (or pass `redirect_uri` to connect start)

## Run live pytest suite

```bash
python3 -m pytest backend/tests/test_gdrive_live_runtime.py -q
```

Notes:

- Tests auto-skip when `GDRIVE_LIVE_ACCESS_TOKEN` is missing.
- These tests validate real provider calls (`about`, `files.list`, `files.get`).

## Run smoke script

```bash
python3 backend/scripts/gdrive_live_smoke.py
```

The script performs:

1. `test_connection_v2`
2. `list_files`
3. `search_files`
4. optional `get_file_metadata`

## Ingestion behavior

`ingest_file_to_knowledge` now uses real file content retrieval and hands off to the existing indexing pipeline:

- Loads file metadata from Google Drive.
- Extracts textual content via `files.export` (Google Docs types) or `files.get?alt=media` (text-like files).
- Creates `knowledge_sources` + `employee_knowledge` records.
- Calls `index_knowledge_entry` for embedding/chunk indexing.
