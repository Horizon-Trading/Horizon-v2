from datetime import datetime, timezone
from news.repository import supabase


def save_signal(signal: dict) -> dict | None:
    """Insert or update a signal; returns None when the score was unchanged.

    The database skips identical rescoring (see skip_unchanged_update), so
    no new row version or history entry is written.
    """
    row = {**signal, "updated_at": datetime.now(timezone.utc).isoformat()}
    response = supabase.table("signals").upsert(row, on_conflict="news_event_id").execute()
    return response.data[0] if response.data else None


def pending_signal_events(batch_size: int = 20) -> list[dict]:
    from news.repository import RECOVERY_COLUMNS

    return (supabase.rpc("pending_signal_events", {"batch_size": batch_size})
            .select(RECOVERY_COLUMNS).execute().data)
