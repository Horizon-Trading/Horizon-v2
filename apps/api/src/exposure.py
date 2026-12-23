"""Which fields each audience may receive, per channel.

Routes pass every response through `expose` last, after any caching, so a field
reaches a client only if it is listed here. Queries in domain.py may read more
for internal use. docs/display-rights.md records the permission for each field.
"""
from . import domain

WHOLE = object()  # pass a nested value through unfiltered (private dashboard only)
OWNER, PUBLIC = "owner", "public"
WEB = "web"


def fields(*names: str, **nested) -> dict:
    return {**dict.fromkeys(names), **nested}


def columns(text: str, **nested) -> dict:
    return fields(*text.split(","), **nested)


_timing = fields("stage", "at", "seconds_since_published", "out_of_order")
_news = columns(domain.NEWS_COLUMNS, ingestion_latency_seconds=None)
_snapshot = columns(domain.SNAPSHOT_COLUMNS, feature_data=WHOLE)
_portfolio_snapshot = columns(domain.PORTFOLIO_SNAPSHOT_COLUMNS, broker_positions=WHOLE)
_prediction = columns(domain.PREDICTION_COLUMNS, inputs=WHOLE, assumptions=WHOLE)
_outcome = {**columns(domain.OUTCOME_COLUMNS), "session_prices": fields("date", "close")}
_revision = fields(*domain.HISTORY_FIELDS)

_outcomes = fields("measured", "gain_rate", "average_return")
_performance = fields(
    "as_of", "versions", filters=fields("from", "to", "version"),
    account=fields("start_date", "end_date", "days", "weekdays", "days_without_value", "days_with_old_prices", "last_recorded_at",
                   "total_return", "trading_pnl", "net_flow", "max_drawdown",
                   series=fields("date", "value", "net_flow", "trading_pnl", "index", "drawdown", "stale", "source")),
    benchmark=fields("symbol", "status", "load_failed", "matched_days", "expected_days", "missing_dates", "account_return",
                     "benchmark_return", series=fields("date", "account", "benchmark")),
    trades=fields("closed_trades", "win_rate", "net_pnl", "gross_pnl", "profit_factor", "trades_without_fees"),
    signals=fields("total", "measured", "pending", "missing_price", "traded", "not_traded", long=_outcomes, watch=_outcomes))

PERMITTED: dict[tuple[str, str], dict[str, dict]] = {
    # Signed-in dashboard: everything the screens use.
    (OWNER, WEB): {
        "session": fields("signed_in", "email", "has_account"),
        "watchlist": fields("id", "name", "tickers"),
        "usage_consent": fields("allowed"),
        "feedback": fields("id", "did_next", "would_miss", "may_contact", "created_at"),
        "alert_preferences": fields("enabled", "paused", "watchlist_id", "min_score", "direction", "quiet_start", "quiet_end", "time_zone"),
        "news": _news,
        "article": columns(domain.ARTICLE_COLUMNS, ingestion_latency_seconds=None, tickers=fields("ticker", "signal_id")),
        "signal": columns(domain.SIGNAL_COLUMNS, analysis=WHOLE, news_event=_news, market_snapshot=_snapshot,
                          timing=_timing, predictions=_prediction, direction=None, trade_state=None,
                          outcome=_outcome,
                          comparable=fields("strategy_version", "event_type", "direction", "horizon_sessions", "signals",
                                            "median", "lowest", "highest")),
        "signal_history": fields("id", "signal_id", "recorded_at", data=_revision),
        "portfolio": fields("open_realized_pnl", trades=WHOLE, snapshot=_portfolio_snapshot,
                            performance=WHOLE, account_check=WHOLE, managed_positions=columns(domain.POSITION_COLUMNS)),
        "order": columns(domain.ORDER_COLUMNS),
        "signal_trade": fields("state", skip=columns(domain.SKIP_COLUMNS),
                               orders=columns(domain.ORDER_COLUMNS, events=columns(domain.ORDER_EVENT_COLUMNS),
                                              executions=columns(domain.EXECUTION_COLUMNS))),
        "trade": columns(domain.POSITION_COLUMNS),
        "performance": _performance,
        "performance_trade": columns(domain.PERFORMANCE_TRADE_COLUMNS),
        "performance_signal": columns(domain.PERFORMANCE_SIGNAL_COLUMNS),
        "feed": fields("state", "checked_at", "last_ingested_at", "heartbeat_at", "open_gaps", "recent_errors"),
    },
    # Anyone, without signing in. Real provider data is not cleared for this
    # audience: apart from "feed", only synthetic records may be passed with it.
    (PUBLIC, WEB): {
        "article": fields("id", "provider", "title", "summary", "event_type", "source", "published_at", "received_at",
                          "ingestion_latency_seconds", tickers=fields("ticker", "signal_id")),
        "signal": fields(
            "id", "ticker", "score", "confidence", "expected_return", "probability_profit",
            "model_version", "created_at", "direction", "trade_state", timing=_timing,
            outcome=_outcome,
            analysis=fields("event_type", "score_kind", "confidence_kind", "direction", "explanation",
                            model=fields("expected_return", "probability_profit", "p05", "median", "p95",
                                         "histogram_edges", "histogram_counts", "rolling_5_session_volatility",
                                         "paths", "horizon_days", "observations", "assumptions")),
            news_event=fields("id", "provider", "ticker", "title", "summary", "event_type", "source",
                              "published_at", "received_at", "ingestion_latency_seconds"),
            market_snapshot=fields("id", "ticker", "price", "volume", "relative_volume", "captured_at",
                                   "available_at",
                                   "price_observed_at", "price_change", "market_adjusted_return", "volatility",
                                   feature_data=fields("status", "feed", "benchmark", "as_of",
                                                       bars=fields("date", "close"),
                                                       benchmark_bars=fields("date", "close"))),
        ),
        "order": fields("id", "signal_id", "ticker", "purpose", "side", "quantity", "limit_price", "status",
                        "filled_quantity", "filled_avg_price", "fee", "fee_source", "reason", "created_at"),
        "trade": fields("signal_id", "ticker", "quantity", "avg_entry_price", "avg_exit_price", "realized_pnl",
                        "fees", "fees_known", "net_pnl",
                        "opened_at", "closed_at"),
        # Invented figures from sample_performance.json, never the real account.
        "performance": _performance,
        "performance_trade": columns(domain.PERFORMANCE_TRADE_COLUMNS),
        "performance_signal": columns(domain.PERFORMANCE_SIGNAL_COLUMNS),
        # Our own operational times, not provider data.
        "feed": fields("state", "checked_at", "last_ingested_at"),
        "beta": fields("open", "contact"),
    },
}


def expose(resource: str, value, audience: str = OWNER, channel: str = WEB):
    """Copy of `value` (one record or a list) holding only permitted fields.

    Raises KeyError for an audience, channel or resource with no policy.
    """
    return _filter(value, PERMITTED[audience, channel][resource])


def _filter(value, allowed):
    if allowed is WHOLE:
        return value
    if isinstance(value, list):
        return [_filter(item, allowed) for item in value]
    if allowed is None:
        # A plain field. An object here is unexpected, so drop its contents.
        return None if isinstance(value, dict) else value
    if not isinstance(value, dict):
        return None
    return {name: _filter(value[name], nested) for name, nested in allowed.items() if name in value}
