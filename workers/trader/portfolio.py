from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import logging
import math
from config import settings
from market_data.market_data import get_latest_quote
from news.repository import supabase
from .broker import request


# A price older than this is stale: 15 minutes in a session, four days outside
# one (a long weekend).
MARK_AGE_OPEN = timedelta(minutes=15)
MARK_AGE_CLOSED = timedelta(days=4)
# Deposits, withdrawals and cash journals.
CASH_FLOW_TYPES = "CSD,CSW,JNLC"

_last_capture: datetime | None = None
_known_flows: dict[str, str] | None = None  # activity id -> date
_clock: tuple[bool, datetime] | None = None
_last_history: dict | None = None
_history_checked: datetime | None = None
_last_written: tuple[dict, datetime] | None = None


def last_capture() -> datetime | None:
    """Read the latest capture time once per process, then track it in memory."""
    global _last_capture
    if _last_capture is None:
        latest=supabase.table("portfolio_snapshots").select("captured_at").order("captured_at",desc=True).limit(1).execute().data
        if latest:
            _last_capture=datetime.fromisoformat(latest[0]["captured_at"])
    return _last_capture


def market_open(now: datetime) -> bool:
    """Broker clock, cached until its reported next open/close transition."""
    global _clock
    if _clock is None or now >= _clock[1]:
        clock=request("GET","/clock")
        is_open=bool(clock.get("is_open"))
        try:
            change=datetime.fromisoformat(clock["next_close" if is_open else "next_open"].replace("Z","+00:00"))
        except (KeyError, TypeError, ValueError, AttributeError):
            change=now
        _clock=(is_open, max(change, now))
    return _clock[0]


def history_rows(history: dict, refreshed_at: datetime) -> list[dict]:
    """Normalize Alpaca's parallel arrays into one row per observation."""
    if not isinstance(history, dict) or not isinstance(history.get("timestamp"), list):
        return []
    def number(value):
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None
    def item(name, index):
        values=history.get(name)
        return number(values[index]) if isinstance(values, list) and index < len(values) else None
    rows=[]
    for index, stamp in enumerate(history["timestamp"]):
        if isinstance(stamp, bool) or not isinstance(stamp, int) or stamp < 0:
            continue
        rows.append({"timeframe": history.get("timeframe") or "1D",
                     "observed_at": datetime.fromtimestamp(stamp, timezone.utc).isoformat(),
                     "equity": item("equity", index), "profit_loss": item("profit_loss", index),
                     "profit_loss_pct": item("profit_loss_pct", index),
                     "base_value": number(history.get("base_value")),
                     "refreshed_at": refreshed_at.isoformat()})
    return rows


def save_history(history: dict) -> None:
    rows=history_rows(history, datetime.now(timezone.utc))
    if rows:
        # Idempotent: replaying the same broker series rewrites the same keys.
        supabase.table("portfolio_history").upsert(rows, on_conflict="timeframe,observed_at").execute()


def value_holdings(positions: list[dict], now: datetime) -> dict:
    """Price each holding with a dated trade, or the broker's undated price."""
    total, stale, missing = Decimal(0), 0, 0
    limit = MARK_AGE_OPEN if positions and market_open(now) else MARK_AGE_CLOSED
    for position in positions:
        try:
            quote = get_latest_quote(position["symbol"])
            price = quote["price"]
            fresh = now - datetime.fromisoformat(quote["observed_at"].replace("Z", "+00:00")) <= limit
        except Exception as exc:
            logging.getLogger(__name__).warning("Holding price unavailable error=%s", type(exc).__name__)
            price, fresh = position.get("current_price"), False
        try:
            value = Decimal(str(position["qty"])) * Decimal(str(price))
        except (ArithmeticError, KeyError):
            value = Decimal("NaN")
        if not value.is_finite():
            missing += 1
            continue
        total += value
        stale += not fresh
    return {"holdings": None if missing else str(total), "stale_marks": stale, "missing_marks": missing}


def save_cash_flows() -> None:
    """Store deposits and withdrawals the broker lists and we do not have yet."""
    global _known_flows
    if _known_flows is None:
        _known_flows = {row["id"]: row["occurred_on"] for row in
                        supabase.table("account_cash_flows").select("id,occurred_on").order("occurred_on", desc=True)
                        .limit(1000).execute().data}
    params = {"activity_types": CASH_FLOW_TYPES, "direction": "asc", "page_size": 100}
    if _known_flows:
        # Look back a week, because entries can be listed late.
        params["after"] = (date.fromisoformat(max(_known_flows.values())) - timedelta(days=7)).isoformat()
    for _ in range(50):
        page = request("GET", "/account/activities", params=params)
        rows = [{"id": item["id"], "kind": item["activity_type"], "occurred_on": item["date"][:10],
                 "amount": item["net_amount"]} for item in page
                if item["id"] not in _known_flows and item.get("status") != "canceled" and Decimal(item["net_amount"])]
        if rows:
            supabase.table("account_cash_flows").upsert(rows, on_conflict="id", ignore_duplicates=True).execute()
            _known_flows.update((row["id"], row["occurred_on"]) for row in rows)
        if len(page) < 100:
            return
        params["page_token"] = page[-1]["id"]
    raise ValueError("Cash flow list exceeded its page limit")


def capture_portfolio() -> None:
    global _last_capture, _last_written
    latest=last_capture()
    now=datetime.now(timezone.utc)
    if latest:
        elapsed=(now-latest).total_seconds()
        if elapsed<settings.portfolio_open_interval_seconds:
            return
        # Use the broker clock (holidays, early closes) rather than fixed hours.
        if elapsed<settings.portfolio_closed_interval_seconds and (
                # Disabled execution cannot change the account through Horizon.
                not settings.paper_trading_enabled or not market_open(now)):
            return
    account=request("GET","/account")
    positions=request("GET","/positions")
    values={key:Decimal(str(account[key])) for key in ("equity","cash","buying_power")}
    if any(not value.is_finite() for value in values.values()):
        raise ValueError("Nonfinite broker account value")
    row={key:str(value) for key,value in values.items()}
    row["trading_enabled"]=settings.paper_trading_enabled
    fields=("symbol","qty","avg_entry_price","current_price","market_value","unrealized_pl")
    row["broker_positions"]=[{key:position.get(key) for key in fields} for position in positions]
    row.update(value_holdings(positions, now))
    if settings.portfolio_history_enabled and (
            _history_checked is None or (now-_history_checked).total_seconds()>=settings.portfolio_history_refresh_seconds):
        refresh_history(now, row)
    _last_capture=now
    state={key:value for key,value in row.items() if key!="history_error"}
    if (_last_written and _last_written[0]==state and "history_error" not in row
            and (now-_last_written[1]).total_seconds()<settings.portfolio_unchanged_max_seconds):
        # Nothing changed since the last stored observation.
        return
    supabase.table("portfolio_snapshots").insert(row).execute()
    _last_written=(state, now)


def refresh_history(now: datetime, row: dict) -> None:
    global _last_history, _history_checked
    try:
        history=request("GET","/account/portfolio/history",params={"period":"1M","timeframe":"1D","cashflow_types":"ALL"})
        save_cash_flows()
        # Daily history changes at most a few times a day; store it only when
        # it differs from the copy this process last wrote.
        if history!=_last_history:
            save_history(history)
            _last_history=history
        _history_checked=now
    except Exception as exc:
        row["history_error"]=type(exc).__name__
        logging.getLogger(__name__).warning("Portfolio history unavailable error=%s",type(exc).__name__)
