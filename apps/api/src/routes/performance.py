import logging
from datetime import date, datetime, timedelta, timezone
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from ..cache import DEPENDENCY_ERRORS, cached, ttl_seconds
from ..db import supabase
from ..exposure import expose
from ..performance import report

router = APIRouter(prefix="/performance", tags=["performance"])
BENCHMARK = "SPY"
DEFAULT_DAYS, MAX_DAYS = 90, 366


def filters(from_: Annotated[date | None, Query(alias="from")] = None, to: date | None = None,
            version: Annotated[str | None, Query(max_length=64, pattern=r"^[A-Za-z0-9._-]+$")] = None) -> dict:
    """Both days are New York days and both are included."""
    to = to or datetime.now(ZoneInfo("America/New_York")).date()
    if from_ is None:
        from_ = max(to, date(1971, 1, 1)) - timedelta(days=DEFAULT_DAYS - 1)
    if from_ > to:
        raise HTTPException(status_code=422, detail="'from' must not be after 'to'")
    if (to - from_).days >= MAX_DAYS:
        raise HTTPException(status_code=422, detail=f"The period must not be longer than {MAX_DAYS} days")
    return {"from": from_.isoformat(), "to": to.isoformat(), "version": version}


Filters = Annotated[dict, Depends(filters)]


def parameters(chosen: dict) -> dict:
    return {"from_day": chosen["from"], "to_day": chosen["to"], "version": chosen["version"]}


def cache_seconds() -> float:
    # Daily figures: a minute old is current enough.
    return max(60, ttl_seconds()) if ttl_seconds() else 0


def benchmark_prices(chosen: dict) -> list[dict] | None:
    """None when the prices cannot be read, so the account stays visible."""
    try:
        return (supabase.table("benchmark_prices").select("session_date,close").eq("symbol", BENCHMARK)
                .gte("session_date", chosen["from"]).lte("session_date", chosen["to"])
                .order("session_date").limit(MAX_DAYS).execute().data)
    except DEPENDENCY_ERRORS as exc:
        logging.getLogger(__name__).warning("Benchmark unavailable error=%s", type(exc).__name__)
        return None


@router.get("")
def get_performance(chosen: Filters, response: Response):
    def load():
        data = supabase.rpc("performance_summary", parameters(chosen)).execute().data
        return report(data, benchmark_prices(chosen), BENCHMARK, chosen, datetime.now(timezone.utc).isoformat())

    return expose("performance", cached(("performance", *chosen.values()), load, ttl=cache_seconds(), response=response))


def details(function: str, chosen: dict, limit: int, offset: int, response: Response):
    return cached((function, *chosen.values(), limit, offset), ttl=cache_seconds(), response=response, compute=lambda: (
        supabase.rpc(function, {**parameters(chosen), "row_limit": limit, "row_offset": offset}).execute().data))


@router.get("/trades")
def get_performance_trades(chosen: Filters, response: Response, limit: int = Query(50, ge=1, le=100),
                           offset: int = Query(0, ge=0, le=100000)):
    return expose("performance_trade", details("performance_trades", chosen, limit, offset, response))


@router.get("/signals")
def get_performance_signals(chosen: Filters, response: Response, limit: int = Query(50, ge=1, le=100),
                            offset: int = Query(0, ge=0, le=100000)):
    return expose("performance_signal", details("performance_signals", chosen, limit, offset, response))
