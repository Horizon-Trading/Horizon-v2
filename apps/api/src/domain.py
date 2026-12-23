import binascii
from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import datetime, timezone
from uuid import UUID

# Public news event fields. Never includes raw_data (the provider payload).
NEWS_COLUMNS = ("id,provider,provider_event_id,article_id,ticker,title,url,published_at,received_at,"
                "source,author,event_type,summary,recovered,created_at,snapshot_attempts,snapshot_error")
SESSION_COLUMNS = "user_id,email"
ALERT_PREFERENCE_COLUMNS = "enabled,paused,watchlist_id,min_score,direction,quiet_start,quiet_end,time_zone"
FEEDBACK_COLUMNS = "id,did_next,would_miss,may_contact,created_at"
WATCHLIST_COLUMNS = "id,name,created_at,tickers:watchlist_tickers(ticker)"
ARTICLE_COLUMNS = "id,provider,title,url,summary,event_type,source,author,published_at,received_at,recovered"
SNAPSHOT_COLUMNS = ("id,news_event_id,ticker,price,volume,relative_volume,market_cap,float_shares,captured_at,"
                    "available_at,price_observed_at,price_change,market_adjusted_return,volatility,feature_data")
# Nested resources for joined signal reads: no provider payloads, no
# recovery bookkeeping columns.
SIGNAL_RELATIONS = (f"news_event:news_events({NEWS_COLUMNS}),"
                    f"market_snapshot:market_snapshots!signals_market_snapshot_id_fkey({SNAPSHOT_COLUMNS})")
# Full signal row for the detail page.
SIGNAL_COLUMNS = ("id,news_event_id,market_snapshot_id,ticker,score,confidence,expected_return,"
                  "probability_profit,model_version,strategy_version,analysis,created_at,updated_at")
OUTCOME_COLUMNS = "status,return_fraction,horizon_sessions,reference_date,reference_price,outcome_date,outcome_price,session_prices"
PREDICTION_COLUMNS = ("strategy_version,decided_at,model_version,direction,score,expected_return,probability_profit,"
                      "horizon_days,inputs,assumptions")
HISTORY_FIELDS = ("strategy_version", "model_version", "score", "confidence", "expected_return", "probability_profit",
                  "updated_at")
PORTFOLIO_SNAPSHOT_COLUMNS = ("id,captured_at,equity,cash,buying_power,trading_enabled,broker_positions,history_error,"
                              "holdings,stale_marks,missing_marks")
FEED_GAP_COLUMNS = "id,started_at,ended_at,status,articles_checked,attempts,error,resolved_at"
WORKER_STATUS_COLUMNS = "component,status,error,updated_at,recent_errors,errors_since"
POSITION_COLUMNS = "entry_order_id,ticker,quantity,avg_entry_price,realized_pnl,fees,fees_known,net_pnl,opened_at,closed_at,updated_at"
ORDER_COLUMNS = ("id,signal_id,entry_order_id,client_order_id,broker_order_id,ticker,purpose,side,quantity,"
                 "limit_price,status,filled_quantity,filled_avg_price,broker_updated_at,exposure_closed,"
                 "reason,error,submission_attempts,strategy_version,fee,fee_source,"
                 "reference_price,created_at,updated_at")
ORDER_EVENT_COLUMNS = "status,filled_quantity,occurred_at"
EXECUTION_COLUMNS = "quantity,price,source,observed_at"
SKIP_COLUMNS = "reason,decided_at"
PERFORMANCE_TRADE_COLUMNS = ("entry_order_id,signal_id,ticker,strategy_version,opened_at,closed_at,realized_pnl,fees,"
                             "fees_known,net_pnl")
PERFORMANCE_SIGNAL_COLUMNS = ("signal_id,ticker,strategy_version,direction,available_at,status,traded,reference_date,"
                              "outcome_date,return_fraction")


def parse_time(value: str | None) -> datetime | None:
    try:
        at = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return at.astimezone(timezone.utc) if at.tzinfo else None
    except (ValueError, AttributeError):
        return None


def news_with_latency(row: dict) -> dict:
    """Signed latency exposes clock skew instead of silently replacing it."""
    result = dict(row)
    received, published = parse_time(row.get("received_at")), parse_time(row.get("published_at"))
    known = received is not None and published is not None
    result["ingestion_latency_seconds"] = (received - published).total_seconds() if known else None
    # Original provider payload stays in storage, not in public feed responses.
    result.pop("raw_data", None)
    return result


def signal_timing(signal: dict) -> list[dict]:
    """The stages behind a signal, in order, in UTC.

    `seconds_since_published` is null when either time is unknown. A stage is
    `out_of_order` when it is earlier than a stage that should precede it.
    """
    event, snapshot = signal.get("news_event") or {}, signal.get("market_snapshot") or {}
    published = latest = parse_time(event.get("published_at"))
    stages = []
    for stage, value in (("published", event.get("published_at")), ("received", event.get("received_at")),
                         ("snapshot_available", snapshot.get("available_at")),
                         ("signal_created", signal.get("created_at"))):
        at = parse_time(value)
        stages.append({"stage": stage, "at": at.isoformat() if at else None,
                       "seconds_since_published": (at - published).total_seconds() if at and published else None,
                       "out_of_order": bool(at and latest and at < latest)})
        latest = max((time for time in (latest, at) if time), default=None)
    return stages


def encode_cursor(timestamp: str, row_id: str) -> str:
    return urlsafe_b64encode(f"{timestamp}|{row_id}".encode()).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[str, str]:
    """Return (timestamp, id) from an opaque feed cursor; ValueError if invalid."""
    try:
        timestamp, row_id = urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode().split("|", 1)
        datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        UUID(row_id)
    except (ValueError, UnicodeDecodeError, binascii.Error) as exc:
        raise ValueError("Invalid cursor") from exc
    return timestamp, row_id


def keyset(query, column: str, cursor: str | None):
    """Rows after the cursor for an `order by column desc, id` feed.

    The `lte` bound is an index condition on (column desc, id); the `or`
    only filters rows sharing the boundary timestamp.
    """
    if cursor is None:
        return query
    timestamp, row_id = decode_cursor(cursor)
    # Quoted: timestamps contain '.', ':' and '+', which PostgREST logic trees reserve.
    return query.lte(column, timestamp).or_(f'{column}.lt."{timestamp}",id.gt.{row_id}')
