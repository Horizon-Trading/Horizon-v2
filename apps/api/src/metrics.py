"""Definitions behind the reported trading results (docs/performance-method.md)."""
import math


def finite(value) -> bool:
    return not isinstance(value, bool) and isinstance(value, (float, int)) and math.isfinite(value)


def number(value) -> float | None:
    """PostgREST may send numerics as strings or numbers."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if finite(value) else None


def trade_totals(trades: list[dict]) -> dict:
    """Totals of closed trades, in the shape portfolio_trade_stats() returns."""
    nets = [number(trade["net_pnl"]) or 0.0 for trade in trades]
    return {"closed_trades": len(nets), "winning_trades": sum(net > 0 for net in nets), "closed_net_pnl": sum(nets),
            "closed_gross_pnl": sum(number(trade["realized_pnl"]) or 0.0 for trade in trades),
            "net_gains": sum(net for net in nets if net > 0), "net_losses": -sum(net for net in nets if net < 0),
            "trades_without_fees": sum(not trade["fees_known"] for trade in trades)}


def trade_metrics(totals: dict) -> dict:
    """Ratios are None when they are undefined, never zero or infinite."""
    closed, losses = totals["closed_trades"], number(totals["net_losses"]) or 0.0
    return {"closed_trades": closed, "win_rate": totals["winning_trades"] / closed if closed else None,
            "net_pnl": number(totals["closed_net_pnl"]) if closed else None,
            "gross_pnl": number(totals["closed_gross_pnl"]) if closed else None,
            "profit_factor": (number(totals["net_gains"]) or 0.0) / losses if losses else None,
            "trades_without_fees": totals["trades_without_fees"]}


def max_drawdown(levels: list[float]) -> float | None:
    """Largest fall from an earlier peak, as a fraction of that peak."""
    if not levels or levels[0] <= 0:
        return None
    peak, drawdown = levels[0], 0.0
    for level in levels:
        peak = max(peak, level)
        drawdown = max(drawdown, (peak - level) / peak)
    return drawdown
