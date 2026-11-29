from typing import Any, cast
from datetime import datetime, timedelta, timezone

from supabase import ClientOptions, create_client
from config import settings

# The worker's only Supabase client: every repository imports it so the
# process keeps one PostgREST connection pool.
supabase = create_client(
    settings.supabase_url,
    settings.supabase_secret_key,
    # Bounded: a stalled request fails as a transient error and is retried
    # with backoff instead of blocking a cycle for the client default (120 s).
    options=ClientOptions(postgrest_client_timeout=settings.database_timeout_seconds),
)


def save_article(article: dict) -> dict:
    response = (
        supabase.table("news_articles")
        .upsert(article, on_conflict="provider,provider_article_id")
        .execute()
    )
    if response.data:
        return cast(dict[str, Any], response.data[0])
    # Identical or stale replays are skipped by a trigger and return no row.
    existing = (
        supabase.table("news_articles").select("id")
        .eq("provider", article["provider"])
        .eq("provider_article_id", article["provider_article_id"])
        .limit(1).execute().data
    )
    if not existing:
        raise RuntimeError("Article write returned no persisted row")
    return cast(dict[str, Any], existing[0])


def _unchanged_events(events: list[dict], written: list[dict]) -> list[dict]:
    """Read back events whose identical replay the database skipped."""
    seen = {row["ticker"] for row in written}
    missing = [event for event in events if event["ticker"] not in seen]
    if not missing:
        return []
    rows = (supabase.table("news_events").select(RECOVERY_COLUMNS)
            .eq("provider", missing[0]["provider"])
            .eq("provider_event_id", missing[0]["provider_event_id"])
            .in_("ticker", [event["ticker"] for event in missing]).execute().data)
    if len(rows) != len(missing):
        raise RuntimeError("News event write returned no persisted row")
    return rows


def save_events(events: list[dict]) -> list[dict]:
    """Upsert every ticker event of one article in a single request."""
    response = (
        supabase.table("news_events")
        .upsert(events, on_conflict="provider,provider_event_id,ticker")
        .execute()
    )
    written = cast(list[dict[str, Any]], response.data)
    return written + _unchanged_events(events, written)


def save_event(event: dict) -> dict:
    response = (
        supabase.table("news_events")
        .upsert(
            event,
            on_conflict="provider,provider_event_id,ticker",
        )
        .execute()
    )
    written = cast(list[dict[str, Any]], response.data)
    return (written + _unchanged_events([event], written))[0]


def record_snapshot_attempt(event: dict, error: str | None = None) -> None:
    attempts = event.get("snapshot_attempts", 0) + 1
    supabase.table("news_events").update({
        "snapshot_attempts": attempts,
        "next_snapshot_attempt_at": (datetime.now(timezone.utc) + timedelta(seconds=min(30 * 2 ** min(attempts - 1, 6), 1800))).isoformat(),
        "snapshot_error": error,
    }).eq("id", event["id"]).execute()


def record_signal_failure(event: dict, error: str) -> None:
    attempts = event.get("signal_attempts", 0) + 1
    supabase.table("news_events").update({
        "signal_attempts": attempts,
        "next_signal_attempt_at": (datetime.now(timezone.utc) + timedelta(seconds=min(60 * 2 ** min(attempts - 1, 6), 3600))).isoformat(),
    }).eq("id", event["id"]).execute()


# Columns recovery needs; legacy rows may still carry raw provider payloads.
RECOVERY_COLUMNS = ("id,provider,ticker,title,event_type,published_at,"
                    "snapshot_attempts,next_snapshot_attempt_at,signal_attempts,"
                    "awaiting_snapshot,awaiting_signal")


def pending_snapshot_events(batch_size: int = 20) -> list[dict]:
    return cast(list[dict], supabase.rpc("pending_snapshot_events", {"batch_size": batch_size})
                .select(RECOVERY_COLUMNS).execute().data)
