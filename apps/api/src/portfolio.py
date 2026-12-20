from datetime import datetime
from .metrics import finite, max_drawdown, number


def history_from_rows(rows: list[dict]) -> dict | None:
    """Convert normalized portfolio_history rows into Alpaca's response shape."""
    if not rows:
        return None
    return {"timestamp":[int(datetime.fromisoformat(row["observed_at"].replace("Z","+00:00")).timestamp()) for row in rows],
            "equity":[number(row.get("equity")) for row in rows],
            "profit_loss_pct":[number(row.get("profit_loss_pct")) for row in rows],
            "base_value":number(rows[-1].get("base_value"))}


def performance(history: dict | None) -> dict:
    result={"total_return":None,"max_drawdown":None,"equity_curve":[],"period":"1M"}
    if not isinstance(history,dict):
        return result
    timestamps=history.get("timestamp") or []
    equities=history.get("equity") or []
    pnl=history.get("profit_loss_pct") or []
    result["equity_curve"]=[{"timestamp":time,"equity":equity} for time,equity in zip(timestamps,equities)
                            if finite(time) and finite(equity) and equity>=0]
    # Use the provider's P&L series rather than treating deposits as trading gains.
    if not finite(history.get("base_value")) or history["base_value"]<=0 or not pnl or len(pnl)!=len(timestamps):
        return result
    if not all(finite(value) and value>=-1 for value in pnl):
        return result
    result["total_return"]=pnl[-1]
    result["max_drawdown"]=max_drawdown([1.0]+[1+value for value in pnl])
    return result
