from datetime import date
from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from .. import watchlists
from ..accounts import account
from ..cache import cached
from ..db import supabase
from ..domain import (EXECUTION_COLUMNS, HISTORY_FIELDS, ORDER_COLUMNS, ORDER_EVENT_COLUMNS, OUTCOME_COLUMNS, PREDICTION_COLUMNS,
                      SIGNAL_COLUMNS, SIGNAL_RELATIONS, SKIP_COLUMNS, decode_cursor, encode_cursor, news_with_latency, signal_timing)
from ..exposure import expose

HISTORY_COLUMNS = "id,signal_id,recorded_at," + ",".join(f"{key}:data->{key}" for key in HISTORY_FIELDS)

router = APIRouter(
    prefix="/signals",
    tags=["signals"],
)


def filters(ticker: Annotated[str | None, Query(pattern=r"^[A-Za-z][A-Za-z0-9./-]{0,14}$")] = None,
            from_: Annotated[date | None, Query(alias="from")] = None, to: date | None = None,
            direction: Literal["long", "watch"] | None = None,
            min_score: Annotated[float | None, Query(ge=0, le=100, allow_inf_nan=False)] = None) -> dict:
    """Both days are New York days and both are included."""
    if from_ and to and from_ > to:
        raise HTTPException(status_code=422, detail="'from' must not be after 'to'")
    return {"ticker_filter": ticker.upper() if ticker else None, "from_day": from_.isoformat() if from_ else None,
            "to_day": to.isoformat() if to else None, "direction_filter": direction, "min_score": min_score}


@router.get("")
def get_signals(request: Request, response: Response, chosen: Annotated[dict, Depends(filters)], limit: int = Query(50, ge=1, le=100),
                offset: int = Query(0, ge=0, le=100000), cursor: str | None = Query(None, max_length=200),
                watchlist: UUID | None = None):
    """Feed of signal summaries; /signals/{id} has full analysis.

    `cursor` (from X-Next-Cursor) pages by key instead of offset. `watchlist` keeps
    only the symbols of one of the visitor's own lists.
    """
    page = {"row_limit": limit, "row_offset": 0 if cursor else offset, "after_time": None, "after_id": None}
    if cursor:
        try:
            page["after_time"], page["after_id"] = decode_cursor(cursor)
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid cursor")
    symbols = watchlists.tickers(account(request), str(watchlist)) if watchlist else None
    if symbols == []:
        return []
    parameters = {**page, **chosen, "ticker_list": symbols}
    rows = cached(("signals", str(parameters)), lambda: supabase.rpc("signal_feed", parameters).execute().data, response=response)
    if len(rows) == limit:
        response.headers["X-Next-Cursor"] = encode_cursor(rows[-1]["created_at"], rows[-1]["id"])
    return expose("signal", [enrich_signal(row) for row in rows])


@router.get("/{signal_id}")
def get_signal(signal_id: UUID):
    response = (
        supabase.table("signals")
        .select(SIGNAL_COLUMNS + "," + SIGNAL_RELATIONS)
        .eq("id", str(signal_id))
        .limit(1)
        .execute()
    )

    if not response.data:
        raise HTTPException(status_code=404, detail="Signal not found")
    # Oldest first: the first one is the original prediction.
    predictions = (supabase.table("signal_predictions").select(PREDICTION_COLUMNS).eq("signal_id", str(signal_id))
                   .order("id").limit(20).execute().data)
    outcome = (supabase.table("signal_outcomes").select(OUTCOME_COLUMNS).eq("signal_id", str(signal_id))
               .limit(1).execute().data)
    comparable = supabase.rpc("comparable_outcomes", {"selected": str(signal_id)}).execute().data if outcome else None
    return expose("signal", {**enrich_signal(response.data[0]), "timing": signal_timing(response.data[0]),
                             "direction": (response.data[0].get("analysis") or {}).get("direction"),
                             "outcome": outcome[0] if outcome else None, "comparable": comparable, "predictions": predictions})


@router.get("/{signal_id}/history")
def get_signal_history(signal_id: UUID, limit: int = Query(50, ge=1, le=100)):
    """Revisions newest first: the current signal, then superseded revisions."""
    current = (supabase.table("signals").select("id,created_at," + ",".join(HISTORY_FIELDS))
               .eq("id", str(signal_id)).limit(1).execute().data)
    if not current:
        raise HTTPException(status_code=404, detail="Signal not found")
    signal = current[0]
    latest = {key: signal.get(key) for key in HISTORY_FIELDS}
    rows = (supabase.table("signal_history").select(HISTORY_COLUMNS).eq("signal_id", str(signal_id))
            .order("recorded_at", desc=True).order("id", desc=True).limit(limit).execute().data)
    # Keep the response shape ({..., data: {...}}) while transferring only the
    # revision fields instead of each full signal row with its analysis JSON.
    # id 0 marks the current revision; stored history ids start at 1.
    revisions = [{"id": 0, "signal_id": signal["id"], "recorded_at": signal["updated_at"] or signal["created_at"],
                  "data": latest}]
    for row in rows:
        data = {key: row.get(key) for key in HISTORY_FIELDS}
        if data == latest:
            continue  # rows recorded before history kept only superseded revisions
        revisions.append({"id": row["id"], "signal_id": row["signal_id"], "recorded_at": row["recorded_at"],
                          "data": data})
    return expose("signal_history", revisions[:limit])


@router.get("/{signal_id}/trade")
def get_signal_trade(signal_id: UUID):
    """What the paper trader did with a signal: its orders, or why it was skipped."""
    orders = (supabase.table("orders")
              .select(f"{ORDER_COLUMNS},events:order_events({ORDER_EVENT_COLUMNS}),executions({EXECUTION_COLUMNS})")
              .eq("signal_id", str(signal_id)).order("created_at").limit(20).execute().data)
    for order in orders:
        order["events"].sort(key=lambda event: event["occurred_at"])
        order["executions"].sort(key=lambda fill: fill["observed_at"])
    skip = (supabase.table("trade_skips").select(SKIP_COLUMNS).eq("signal_id", str(signal_id))
            .limit(1).execute().data)
    # An earlier skip reason no longer matters once a signal was ordered.
    state = "ordered" if orders else "skipped" if skip else "not_evaluated"
    return expose("signal_trade", {"state": state, "skip": skip[0] if skip and not orders else None,
                                   "orders": orders})


def enrich_signal(row: dict) -> dict:
    result = dict(row)
    if result.get("news_event"):
        result["news_event"] = news_with_latency(result["news_event"])
    return result
