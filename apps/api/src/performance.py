"""Assemble the performance page from stored records. No database access here."""
from datetime import date

from .benchmark import align
from .equity import daily_equity
from .metrics import drawdowns, signal_statistics, trade_metrics


def report(data: dict, prices: list[dict] | None, symbol: str, filters: dict, as_of: str) -> dict:
    """`data` has the shape of performance_summary(); `prices` is None if they could not be read."""
    points = daily_equity(data["days"], data["flows"], data["fees"])
    valued = [point for point in points if point["index"] is not None]
    for point, fall in zip(valued, drawdowns([point["index"] for point in valued])):
        point["drawdown"] = round(fall, 6)
    weekdays = [point for point in points if date.fromisoformat(point["date"]).weekday() < 5]
    enough = len(valued) > 1
    return {
        "filters": filters, "as_of": as_of, "versions": data["versions"],
        # The account runs one strategy at a time, so its value has no version.
        "account": {
            "series": [{"value": point["equity"], **point} for point in points],
            "start_date": valued[0]["date"] if valued else None, "end_date": valued[-1]["date"] if valued else None,
            "days": len(valued), "weekdays": len(weekdays), "days_without_value": len(points) - len(valued),
            "days_with_old_prices": sum(point["stale"] for point in points),
            "last_recorded_at": data["days"][-1]["captured_at"] if data["days"] else None,
            "total_return": round(valued[-1]["index"] / 100 - 1, 6) if enough else None,
            "trading_pnl": valued[-1]["trading_pnl"] if enough else None,
            "net_flow": sum(point["net_flow"] for point in points),
            "max_drawdown": max(point["drawdown"] for point in valued) if enough else None,
        },
        "benchmark": {"symbol": symbol, **align(points, prices or []), "load_failed": prices is None},
        "trades": trade_metrics(data["trades"]),
        "signals": signal_statistics(data["signals"]),
    }
