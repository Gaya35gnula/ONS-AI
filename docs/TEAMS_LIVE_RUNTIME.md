# Microsoft Teams Live Runtime Validation (No Mocks)

Use this guide to validate Microsoft Teams connector runtime behavior with real Microsoft Graph OAuth credentials.

## Required environment variables

- `TEAMS_LIVE_ACCESS_TOKEN`

Optional:

- `TEAMS_LIVE_REFRESH_TOKEN`
- `TEAMS_TEST_TEAM_ID` (for channels/messages checks)
- `TEAMS_TEST_CHANNEL_ID` (for channels/messages checks)
- `TEAMS_TEST_MEETING_ID` (for meeting details check)
- `TEAMS_LIVE_SEND=1` (to enable live channel send)

For OAuth start/callback in the API:

- `TEAMS_CLIENT_ID`
- `TEAMS_CLIENT_SECRET`
- `TEAMS_REDIRECT_URI` (or pass `redirect_uri` to connect start)
- `TEAMS_TENANT_ID` (optional, default `common`)
- `TEAMS_OAUTH_SCOPES` (optional override)

## Run live pytest suite

```bash
python3 -m pytest backend/tests/test_teams_live_runtime.py -q
```

Notes:

- Tests auto-skip when `TEAMS_LIVE_ACCESS_TOKEN` is missing.
- Write action (`send_channel_message`) is opt-in with `TEAMS_LIVE_SEND=1`.

## Run smoke script

```bash
python3 backend/scripts/teams_live_smoke.py
```

The script performs:

1. `test_connection_v2`
2. `list_teams`
3. `list_meetings`
4. optional `list_channels` + `read_channel_messages`
5. optional `send_channel_message`
6. optional `get_meeting_details`
