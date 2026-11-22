from uuid import UUID
from fastapi import APIRouter, HTTPException, Query, Response
from ..db import supabase
from ..domain import SIGNAL_RELATIONS, SIGNAL_SUMMARY_COLUMNS, encode_cursor, keyset, news_with_latency

HISTORY_FIELDS = ("model_version", "score", "confidence", "expected_return", "probability_profit", "updated_at")
HISTORY_COLUMNS = "id,signal_id,recorded_at," + ",".join(f"{key}:data->{key}" for key in HISTORY_FIELDS)

router = APIRouter(
    prefix="/signals",
    tags=["signals"],
)


@router.get("")
def get_signals(response: Response, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
                cursor: str | None = Query(None, max_length=200)):
    """Feed of lightweight signal summaries; /signals/{id} has full analysis.

    `cursor` (from X-Next-Cursor) pages by key instead of offset.
    """
    query = supabase.table("signals").select(SIGNAL_SUMMARY_COLUMNS)
    try:
        query = keyset(query, "created_at", cursor)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid cursor")
    query = query.order("created_at", desc=True).order("id")
    rows = (query.limit(limit) if cursor else query.range(offset, offset + limit - 1)).execute().data
    if len(rows) == limit:
        response.headers["X-Next-Cursor"] = encode_cursor(rows[-1]["created_at"], rows[-1]["id"])
    return [enrich_signal(row) for row in rows]


@router.get("/{signal_id}")
def get_signal(signal_id: UUID):
    response = (
        supabase.table("signals")
        .select("*," + SIGNAL_RELATIONS)
        .eq("id", str(signal_id))
        .limit(1)
        .execute()
    )

    if not response.data:
        raise HTTPException(status_code=404, detail="Signal not found")
    return enrich_signal(response.data[0])


@router.get("/{signal_id}/history")
def get_signal_history(signal_id: UUID, limit: int = Query(50, ge=1, le=100)):
    # Existence check only: no joined news, snapshot or analysis payloads.
    exists = supabase.table("signals").select("id").eq("id", str(signal_id)).limit(1).execute()
    if not exists.data:
        raise HTTPException(status_code=404, detail="Signal not found")
    rows = (supabase.table("signal_history").select(HISTORY_COLUMNS).eq("signal_id", str(signal_id))
            .order("recorded_at", desc=True).order("id", desc=True).limit(limit).execute().data)
    # Keep the response shape ({..., data: {...}}) while transferring only the
    # revision fields instead of each full signal row with its analysis JSON.
    return [{"id": row["id"], "signal_id": row["signal_id"], "recorded_at": row["recorded_at"],
             "data": {key: row.get(key) for key in HISTORY_FIELDS}} for row in rows]


def enrich_signal(row: dict) -> dict:
    result = dict(row)
    if result.get("news_event"):
        result["news_event"] = news_with_latency(result["news_event"])
    return result
