"""Keep daily SPY closes, so the paper account can be compared with the market."""
from datetime import date, datetime, time, timedelta, timezone
import logging

from market_data.features import NEW_YORK, clean_bars, fetch_daily_bars
from news.repository import supabase

logger = logging.getLogger(__name__)
SYMBOL = "SPY"
SOURCE = "alpaca_iex_split_adjusted"
# Longer than the longest period the performance page can show.
HISTORY_DAYS = 400

_updated_on: date | None = None


def update_benchmark() -> None:
    """Once per New York day, store completed closes that are new or corrected."""
    global _updated_on
    now = datetime.now(timezone.utc)
    today = now.astimezone(NEW_YORK).date()
    if _updated_on == today:
        return
    midnight = datetime.combine(today, time.min, NEW_YORK)
    bars = fetch_daily_bars([SYMBOL], midnight - timedelta(days=HISTORY_DAYS), midnight - timedelta(microseconds=1))
    closes = {bar["date"]: bar["close"] for bar in clean_bars(bars[SYMBOL], now)}
    if not closes:
        raise ValueError("No benchmark prices returned")
    stored = {row["session_date"]: float(row["close"]) for row in
              supabase.table("benchmark_prices").select("session_date,close").eq("symbol", SYMBOL)
              .gte("session_date", min(closes)).execute().data}
    rows = [{"symbol": SYMBOL, "session_date": day, "close": close, "source": SOURCE, "updated_at": now.isoformat()}
            for day, close in closes.items() if stored.get(day) != close]
    if rows:
        supabase.table("benchmark_prices").upsert(rows, on_conflict="symbol,session_date").execute()
    _updated_on = today
    logger.info("Benchmark prices updated count=%s", len(rows))
