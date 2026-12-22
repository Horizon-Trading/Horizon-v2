"""Measure the price move after every eligible signal, traded or not.

Uses completed daily sessions only. SPY's bars tell which days had a session, so
weekends, holidays and a ticker's own missing days are not confused.
"""
from datetime import date, datetime, time, timedelta, timezone
import logging

import httpx

from market_data.features import NEW_YORK, fetch_daily_bars, valid_price
from news.repository import supabase

logger = logging.getLogger(__name__)
CALENDAR = "SPY"
MARKET_OPEN = time(9, 30)
MAX_ATTEMPTS = 3
BATCH_SIZE = 100
MAX_BATCHES = 10
COLUMNS = "signal_id,available_at,horizon_sessions,attempts,signal:signals(ticker)"


def measure(available_at: datetime, horizon: int, bars: dict[date, dict], sessions: list[date]) -> dict | None:
    """The outcome of one signal, or None while its last session is not complete."""
    later = [day for day in sessions if datetime.combine(day, MARKET_OPEN, NEW_YORK) > available_at]
    if len(later) < horizon:
        return None
    first, last = later[0], later[horizon - 1]
    reference, outcome = (valid_price(bars.get(first, {}).get("o")), valid_price(bars.get(last, {}).get("c")))
    complete = reference is not None and outcome is not None
    # The day of the signal is included, so a chart can continue from earlier prices.
    shown = [day for day in sessions if available_at.astimezone(NEW_YORK).date() <= day <= last]
    return {"status": "measured" if complete else "missing_price",
            "reference_date": first.isoformat(), "reference_price": reference,
            "outcome_date": last.isoformat(), "outcome_price": outcome,
            "return_fraction": outcome / reference - 1 if complete else None,
            "session_prices": [{"date": day.isoformat(), "close": valid_price(bars.get(day, {}).get("c"))} for day in shown]}


def measure_outcomes() -> int:
    """Measure due signals in bounded batches; returns how many were due."""
    total = 0
    for _ in range(MAX_BATCHES):
        count = measure_batch(datetime.now(timezone.utc))
        total += count
        if count < BATCH_SIZE:
            break
    return total


def measure_batch(now: datetime) -> int:
    rows = (supabase.table("signal_outcomes").select(COLUMNS).eq("status", "pending")
            .lte("next_check_at", now.isoformat()).order("next_check_at").order("signal_id")
            .limit(BATCH_SIZE).execute().data)
    if not rows:
        return 0
    start = min(datetime.fromisoformat(row["available_at"]) for row in rows)
    # Today's session may still be running, so it is never used.
    end = datetime.combine(now.astimezone(NEW_YORK).date(), time.min, NEW_YORK) - timedelta(microseconds=1)
    bars = bars_by_day(sorted({row["signal"]["ticker"] for row in rows}), start - timedelta(days=1), end)
    sessions = sorted(bars[CALENDAR])
    if not sessions:
        raise ValueError("No market sessions returned")
    for row in rows:
        result = measure(datetime.fromisoformat(row["available_at"]), row["horizon_sessions"],
                         bars.get(row["signal"]["ticker"], {}), sessions)
        attempts = row["attempts"] + (result is not None)
        if result and (result["status"] == "measured" or attempts >= MAX_ATTEMPTS):
            changes = {**result, "attempts": attempts, "measured_at": now.isoformat()}
        else:
            # Not finished yet, or a price is missing and may still arrive.
            changes = {"attempts": attempts, "next_check_at": (now + timedelta(days=1)).isoformat()}
        supabase.table("signal_outcomes").update(changes).eq("signal_id", row["signal_id"]).execute()
    logger.info("Signal outcomes checked count=%s", len(rows))
    return len(rows)


def bars_by_day(tickers: list[str], start: datetime, end: datetime) -> dict[str, dict[date, dict]]:
    """Daily bars keyed by ticker and New York date; always includes the calendar."""
    try:
        found = fetch_daily_bars([*tickers, CALENDAR], start, end, limit=10000)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code != 400 or not tickers:
            raise
        # One unknown symbol rejects the whole request: split until it is alone.
        if len(tickers) == 1:
            return bars_by_day([], start, end)
        middle = len(tickers) // 2
        return {**bars_by_day(tickers[:middle], start, end), **bars_by_day(tickers[middle:], start, end)}
    return {symbol: {datetime.fromisoformat(bar["t"].replace("Z", "+00:00")).astimezone(NEW_YORK).date(): bar for bar in rows}
            for symbol, rows in found.items()}
