"""Daily account value and trading result, from broker cash and marked holdings."""
from .portfolio import finite


def number(value) -> float | None:
    """PostgREST may send numerics as strings or numbers."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if finite(value) else None


def account_check(snapshot: dict | None) -> dict | None:
    """Cash plus holdings next to the equity the broker reports."""
    if not snapshot or snapshot.get("missing_marks") is None:
        return None  # recorded before holdings were priced separately
    cash, holdings, reported = (number(snapshot.get(key)) for key in ("cash", "holdings", "equity"))
    equity = cash + holdings if cash is not None and holdings is not None else None
    return {"cash": cash, "holdings": holdings, "equity": equity, "reported_equity": reported,
            "difference": round(equity - reported, 2) if equity is not None and reported is not None else None,
            "stale_marks": snapshot["stale_marks"], "missing_marks": snapshot["missing_marks"]}


def daily_equity(snapshots: list[dict], flows: list[dict], fees: list[dict]) -> list[dict]:
    """One point per snapshot day, oldest first.

    `equity` is cash plus holdings minus assumed fees so far. It is null when a
    holding had no price. `trading_pnl` leaves out deposits and withdrawals since
    the first point. `index` starts at 100 and compounds daily returns, treating
    money moved during a day as arriving after that day's trading.
    """
    points: list[dict] = []
    start = previous = previous_day = None
    index, pending_flow, total_flow = 100.0, 0.0, 0.0
    for row in sorted(snapshots, key=lambda row: row["trading_day"]):
        day = row["trading_day"]
        check = account_check(row)
        # Older snapshots only have the broker's own total.
        equity = check["equity"] if check else number(row.get("equity"))
        if equity is not None:
            equity -= sum(number(fee["amount"]) or 0 for fee in fees if fee["trading_day"] <= day)
        flow = 0.0 if previous_day is None else sum(
            number(item["amount"]) or 0 for item in flows if previous_day < item["occurred_on"] <= day)
        previous_day = day
        pending_flow += flow
        total_flow += flow
        point = {"date": day, "equity": equity, "net_flow": flow, "trading_pnl": None, "index": None,
                 "stale": bool(row.get("stale_marks")), "source": "calculated" if check else "broker"}
        if equity is not None:
            if start is None:
                start, total_flow = equity, 0.0
            elif previous:
                index *= (equity - pending_flow) / previous
            point.update(trading_pnl=round(equity - start - total_flow, 2), index=round(index, 4))
            previous, pending_flow = equity, 0.0
        points.append(point)
    return points
