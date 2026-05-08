# PostgreSQL Live Runtime Validation (No Mocks)

Use this to verify PostgreSQL connector behavior with a real database.

## Required environment variables

- `POSTGRES_LIVE_HOST`
- `POSTGRES_LIVE_PORT` (optional, default `5432`)
- `POSTGRES_LIVE_DATABASE`
- `POSTGRES_LIVE_USERNAME`
- `POSTGRES_LIVE_PASSWORD`

Optional:

- `POSTGRES_LIVE_SCHEMA` (default `public`)
- `POSTGRES_LIVE_SSL_MODE`
- `POSTGRES_LIVE_TABLE` (for describe-schema smoke step)

## Run live pytest suite

```bash
python3 -m pytest backend/tests/test_postgres_live_runtime.py -q
```

Notes:

- Tests auto-skip if required env vars are missing.
- All live actions are read-only.

## Run smoke script

```bash
python3 backend/scripts/postgres_live_smoke.py
```

The script performs:

1. `test_connection`
2. `list_tables`
3. optional `describe_schema`
4. `run_read_query` (`SELECT 1 AS ok`)

## Safety defaults

- Connector is V1 read-only.
- Destructive SQL and multi-statement SQL are rejected.
