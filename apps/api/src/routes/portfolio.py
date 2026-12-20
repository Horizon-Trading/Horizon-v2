from fastapi import APIRouter, Query, Response
from ..cache import cached
from ..db import supabase
from ..domain import ORDER_COLUMNS, PORTFOLIO_SNAPSHOT_COLUMNS, POSITION_COLUMNS
from ..equity import account_check
from ..exposure import expose
from ..metrics import number, trade_metrics
from ..portfolio import history_from_rows, performance

router=APIRouter(prefix="/portfolio",tags=["portfolio"])


@router.get("")
def get_portfolio(response: Response):
    return expose("portfolio",cached(("portfolio",), load_portfolio, response=response))


def load_portfolio():
    # Legacy rows may carry a month of history JSON; never transfer it here.
    rows=(supabase.table("portfolio_snapshots").select(PORTFOLIO_SNAPSHOT_COLUMNS)
          .order("captured_at",desc=True).limit(1).execute().data)
    snapshot=rows[0] if rows else None
    history=latest_history()
    stats=supabase.rpc("portfolio_trade_stats").execute().data
    return {"snapshot":snapshot,"performance":performance(history),"account_check":account_check(snapshot),
            "trades":trade_metrics(stats),
            # Exits so far from positions that are still open.
            "open_realized_pnl":number(stats["realized_pnl"])-number(stats["closed_gross_pnl"]),
            "managed_positions":supabase.table("positions").select(POSITION_COLUMNS).gt("quantity",0).execute().data}


def latest_history() -> dict | None:
    """Rebuild the broker's latest one-month daily series from normalized rows."""
    latest=(supabase.table("portfolio_history").select("refreshed_at").eq("timeframe","1D")
            .order("refreshed_at",desc=True).limit(1).execute().data)
    if not latest:
        return None
    rows=(supabase.table("portfolio_history")
          .select("observed_at,equity,profit_loss_pct,base_value")
          .eq("timeframe","1D").eq("refreshed_at",latest[0]["refreshed_at"])
          .order("observed_at").limit(400).execute().data)
    return history_from_rows(rows)


@router.get("/orders")
def get_orders(response:Response,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    return expose("order",cached(("orders",limit,offset),response=response,compute=lambda:(
        supabase.table("orders").select(ORDER_COLUMNS).order("created_at",desc=True).order("id")
        .range(offset,offset+limit-1).execute().data)))


@router.get("/trades")
def get_trades(response:Response,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    return expose("trade",cached(("trades",limit,offset),response=response,compute=lambda:(
        supabase.table("positions").select(POSITION_COLUMNS).not_.is_("closed_at","null")
        .order("closed_at",desc=True).order("entry_order_id").range(offset,offset+limit-1).execute().data)))
