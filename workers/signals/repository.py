from datetime import datetime, timezone
from news.analysis import classify_event
from news.repository import supabase


def save_signal(signal: dict) -> dict | None:
    """Insert or update a signal; returns None when the score was unchanged.

    The database skips identical rescoring (see skip_unchanged_update), so
    no new row version or history entry is written.
    """
    row = {**signal, "updated_at": datetime.now(timezone.utc).isoformat()}
    response = supabase.table("signals").upsert(row, on_conflict="news_event_id").execute()
    return response.data[0] if response.data else None


def as_first_scored(event: dict) -> dict:
    """The event with the headline that was known when it was first scored.

    Rescoring must not use a correction published later. Events without a signal
    are being scored for the first time, so their current text is right.
    """
    signal = (supabase.table("signals").select("created_at").eq("news_event_id", event["id"])
              .limit(1).execute().data)
    if not signal or not event.get("article_id"):
        return event
    # Each revision row holds the text that stood until replaced_at.
    known = (supabase.table("news_article_revisions").select("title:data->>title")
             .eq("article_id", event["article_id"]).gt("replaced_at", signal[0]["created_at"])
             .order("replaced_at").order("id").limit(1).execute().data)
    if not known:
        return event
    return {**event, "title": known[0]["title"], "event_type": classify_event(known[0]["title"])}


def pending_signal_events(batch_size: int = 20) -> list[dict]:
    from news.repository import RECOVERY_COLUMNS

    return (supabase.rpc("pending_signal_events", {"batch_size": batch_size})
            .select(RECOVERY_COLUMNS).execute().data)
