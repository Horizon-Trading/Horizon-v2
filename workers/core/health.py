from datetime import datetime, timezone
from config import settings
from news.repository import supabase


def stale_after(component):
    # A throttled heartbeat is written on the first cycle after the interval.
    cycle = {"recovery": settings.recovery_interval_seconds, "paper_trader": settings.trading_interval_seconds,
             "news_stream": settings.news_feed_check_seconds}[component]
    return settings.heartbeat_interval_seconds + cycle + 120


def healthy():
    try:
        rows = {
            row["component"]: row
            for row in supabase.table("worker_status").select("component,status,updated_at").execute().data
        }
        now = datetime.now(timezone.utc)
        for component in ("recovery", "paper_trader", "news_stream"):
            row = rows.get(component)
            if (
                not row
                or row["status"] == "error"
                or (now - datetime.fromisoformat(row["updated_at"])).total_seconds()
                > stale_after(component)
            ):
                return False
        return rows.get("news_stream", {}).get("status") == "connected"
    except Exception:
        return False


if __name__ == "__main__":
    raise SystemExit(0 if healthy() else 1)
