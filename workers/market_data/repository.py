from typing import Any, cast

from supabase import create_client
from config import settings

supabase = create_client(
    settings.supabase_url,
    settings.supabase_secret_key,
)


def save_snapshot(news_event_id: str, snapshot: dict) -> dict:
    status = (snapshot.get("feature_data") or {}).get("status")
    # Only snapshots whose historical features are still missing need recovery.
    row = {**snapshot, "news_event_id": news_event_id,
           "awaiting_features": status not in ("complete", "insufficient_history")}
    # A replay or two competing retries must not replace the first observation.
    inserted = supabase.table("market_snapshots").upsert(
        row, on_conflict="news_event_id", ignore_duplicates=True,
    ).execute().data
    if inserted:
        return cast(dict[str, Any], inserted[0])
    # Conflict: another writer stored the first observation; return that one.
    saved = get_snapshot(news_event_id)
    if saved is None:
        raise RuntimeError("Snapshot write returned no persisted row")
    return saved


# Fields scoring and reanalysis read; recovery bookkeeping columns are omitted.
SNAPSHOT_COLUMNS = ("id,news_event_id,ticker,price,volume,relative_volume,market_cap,float_shares,"
                    "captured_at,price_observed_at,price_change,market_adjusted_return,volatility,feature_data")


def get_snapshot(news_event_id: str) -> dict | None:
    response = supabase.table("market_snapshots").select(SNAPSHOT_COLUMNS).eq("news_event_id", news_event_id).limit(1).execute()
    return cast(dict[str, Any], response.data[0]) if response.data else None
