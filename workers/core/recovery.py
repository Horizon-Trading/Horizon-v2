from datetime import datetime, timedelta, timezone
import logging
from news.repository import supabase
from market_data.features import get_features
from signals.scoring import score_signal
from signals.repository import as_first_scored, save_signal

MAX_FEATURE_ATTEMPTS = 3
# Only the columns scoring and feature calculation read; never raw payloads.
COLUMNS = ("id,news_event_id,ticker,price,volume,relative_volume,market_cap,float_shares,"
           "captured_at,feature_attempts,"
           "news_event:news_events(id,article_id,provider,ticker,title,event_type)")


def recover_features(batch_size: int = 20) -> int:
    """Recalculate due historical features; returns how many were due."""
    now = datetime.now(timezone.utc)
    rows = (
        supabase.table("market_snapshots")
        .select(COLUMNS)
        .eq("awaiting_features", True)
        .lt("feature_attempts", MAX_FEATURE_ATTEMPTS)
        .lte("next_feature_attempt_at", now.isoformat())
        .order("next_feature_attempt_at")
        .order("id")
        .limit(batch_size)
        .execute()
        .data
    )
    for snapshot in rows:
        event = snapshot.pop("news_event", None)
        if not event or event.get("provider") != "alpaca":
            supabase.table("market_snapshots").update({"awaiting_features": False}).eq(
                "id", snapshot["id"]
            ).execute()
            continue
        attempts = snapshot["feature_attempts"] + 1
        # Persist the attempt first so a crash mid-calculation still counts.
        supabase.table("market_snapshots").update(
            {
                "feature_attempts": attempts,
                "next_feature_attempt_at": (
                    now + timedelta(minutes=5 * attempts)
                ).isoformat(),
            }
        ).eq("id", snapshot["id"]).execute()
        try:
            calculated = get_features(
                snapshot["ticker"], datetime.fromisoformat(snapshot["captured_at"])
            )
            snapshot.update(calculated)
            supabase.table("market_snapshots").update(
                {**calculated, "awaiting_features": False}
            ).eq("id", snapshot["id"]).execute()
            save_signal(score_signal(as_first_scored(event), snapshot))
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Feature recovery failed ticker=%s error=%s",
                snapshot["ticker"],
                type(exc).__name__,
            )
    return len(rows)
