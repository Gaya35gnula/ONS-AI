# Jira Live Runtime Validation (No Mocks)

Use this guide to validate Jira runtime behavior with real Jira Cloud credentials.

## Required environment variables

- `JIRA_BASE_URL` (example: `https://your-domain.atlassian.net`)
- `JIRA_EMAIL`
- `JIRA_API_TOKEN`

Optional write-mode variables:

- `JIRA_LIVE_WRITE=1`
- `JIRA_TEST_PROJECT_KEY` (for `create_issue`)
- `JIRA_TEST_ISSUE_KEY` (for `add_comment` live pytest case)

## Run live pytest suite

```bash
python3 -m pytest backend/tests/test_jira_live_runtime.py -q
```

Notes:

- Tests auto-skip when credentials are missing.
- Write actions are opt-in with `JIRA_LIVE_WRITE=1`.

## Run smoke script

```bash
python3 backend/scripts/jira_live_smoke.py
```

The script performs:

1. `test_connection_v2` via Jira `myself`
2. `list_projects`
3. `search_issues`
4. Optional `create_issue` + `add_comment` in write mode
