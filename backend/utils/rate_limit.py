from datetime import datetime, timedelta


def is_rate_limited(last_events: list[datetime], limit: int, window_seconds: int) -> bool:
    window_start = datetime.utcnow() - timedelta(seconds=window_seconds)
    recent = [event for event in last_events if event >= window_start]
    return len(recent) >= limit
