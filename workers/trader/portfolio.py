from datetime import datetime, timezone
from decimal import Decimal
import logging
from config import settings
from news.repository import supabase
from .broker import request


_last_capture: datetime | None = None
_clock: tuple[bool, datetime] | None = None
_last_history: dict | None = None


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


def capture_portfolio() -> None:
    global _last_capture, _last_history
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
    try:
        history=request("GET","/account/portfolio/history",params={"period":"1M","timeframe":"1D","cashflow_types":"ALL"})
        # Daily history changes at most a few times a day; store it only when
        # it differs from the copy this process last wrote.
        if history!=_last_history:
            row["history"]=history
    except Exception as exc:
        row["history_error"]=type(exc).__name__
        logging.getLogger(__name__).warning("Portfolio history unavailable error=%s",type(exc).__name__)
    supabase.table("portfolio_snapshots").insert(row).execute()
    _last_capture=datetime.now(timezone.utc)
    if "history" in row:
        _last_history=row["history"]
