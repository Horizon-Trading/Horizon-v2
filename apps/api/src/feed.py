"""Whether the news feed is working, from what the workers have recorded."""
from datetime import datetime, timedelta

from .domain import parse_time

# A connected worker with no news for this long is reported as quiet, not broken.
QUIET_AFTER = timedelta(minutes=30)
# Work still waiting this long after it was due means the worker is behind.
DELAYED_AFTER = timedelta(minutes=15)
# Allowance for the check interval and a slow write on top of a heartbeat.
HEARTBEAT_MARGIN = timedelta(minutes=3)


def feed_status(now: datetime, workers: list[dict], last_ingested_at: str | None, oldest_due: str | None,
                open_gaps: int, heartbeat_seconds: int) -> dict:
    """States: live, quiet (connected, but no recent news), delayed (behind on
    work), reconnecting, stopped (no recent heartbeat) and unknown (never seen)."""
    stream = next((row for row in workers if row["component"] == "news_stream"), None)
    heartbeat = parse_time(stream["updated_at"]) if stream else None
    ingested, due = parse_time(last_ingested_at), parse_time(oldest_due)
    if stream is None or heartbeat is None:
        state = "unknown"
    elif now - heartbeat > timedelta(seconds=heartbeat_seconds) + HEARTBEAT_MARGIN:
        state = "stopped"
    elif stream["status"] != "connected":
        state = "reconnecting"
    elif open_gaps or (due and now - due > DELAYED_AFTER):
        state = "delayed"
    elif ingested is None or now - ingested > QUIET_AFTER:
        state = "quiet"
    else:
        state = "live"
    return {"state": state, "checked_at": now.isoformat(), "last_ingested_at": last_ingested_at,
            "heartbeat_at": stream["updated_at"] if stream else None, "open_gaps": open_gaps,
            "recent_errors": sum(recent_errors(row, now) for row in workers)}


def recent_errors(worker: dict, now: datetime) -> int:
    since = parse_time(worker.get("errors_since"))
    return worker["recent_errors"] if since and now - since <= timedelta(days=1) else 0
