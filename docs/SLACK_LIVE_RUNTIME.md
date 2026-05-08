# Slack Live Runtime Validation (No Mocks)

Use this to verify real Slack runtime behavior instead of monkeypatched tests.

## Required environment variables

- `SLACK_BOT_TOKEN` (or `SLACK_ACCESS_TOKEN`)
- `SLACK_TEST_CHANNEL_ID` (recommended for message/history checks)

Optional:

- `SLACK_LIVE_SEND=1` to allow posting a real message in the test channel.

## Run live pytest suite

```bash
python3 -m pytest backend/tests/test_slack_live_runtime.py -q
```

Notes:

- Tests auto-skip if required env vars are missing.
- `send_message` live test is disabled unless `SLACK_LIVE_SEND=1`.

## Run smoke script

```bash
python3 backend/scripts/slack_live_smoke.py
```

The script performs:

1. `auth.test` via `test_connection_v2`
2. `list_channels`
3. `read_channel_messages` (if `SLACK_TEST_CHANNEL_ID` is set)
4. `send_message` (only when `SLACK_LIVE_SEND=1`)

## Safety defaults

- Read checks run by default.
- Write operation is opt-in only.
