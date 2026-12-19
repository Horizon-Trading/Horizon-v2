import binascii
from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import datetime
from uuid import UUID

# Public news event fields. Never includes raw_data (the provider payload).
NEWS_COLUMNS = ("id,provider,provider_event_id,article_id,ticker,title,url,published_at,received_at,"
                "source,author,event_type,summary,created_at,snapshot_attempts,snapshot_error")
SNAPSHOT_COLUMNS = ("id,news_event_id,ticker,price,volume,relative_volume,market_cap,float_shares,captured_at,"
                    "price_observed_at,price_change,market_adjusted_return,volatility,feature_data")
# Nested resources for joined signal reads: no provider payloads, no
# recovery bookkeeping columns.
SIGNAL_RELATIONS = (f"news_event:news_events({NEWS_COLUMNS}),"
                    f"market_snapshot:market_snapshots!signals_market_snapshot_id_fkey({SNAPSHOT_COLUMNS})")
# Full signal row for the detail page.
SIGNAL_COLUMNS = ("id,news_event_id,market_snapshot_id,ticker,score,confidence,expected_return,"
                  "probability_profit,model_version,analysis,created_at,updated_at")
# Lightweight feed shape: no analysis JSON, feature history or article text.
SIGNAL_SUMMARY_COLUMNS = ("id,news_event_id,market_snapshot_id,ticker,score,confidence,expected_return,"
                          "probability_profit,model_version,created_at,updated_at,"
                          "news_event:news_events(id,provider,ticker,title,published_at),"
                          "market_snapshot:market_snapshots!signals_market_snapshot_id_fkey"
                          "(id,price,volume,relative_volume,captured_at)")
HISTORY_FIELDS = ("model_version", "score", "confidence", "expected_return", "probability_profit", "updated_at")
PORTFOLIO_SNAPSHOT_COLUMNS = "id,captured_at,equity,cash,buying_power,trading_enabled,broker_positions,history_error"
WORKER_STATUS_COLUMNS = "component,status,error,updated_at"
POSITION_COLUMNS = "entry_order_id,ticker,quantity,avg_entry_price,realized_pnl,opened_at,closed_at,updated_at"
ORDER_COLUMNS = ("id,signal_id,entry_order_id,client_order_id,broker_order_id,ticker,purpose,side,quantity,"
                 "limit_price,status,filled_quantity,filled_avg_price,broker_updated_at,exposure_closed,"
                 "reason,error,submission_attempts,created_at,updated_at")


def news_with_latency(row: dict) -> dict:
    """Signed latency exposes clock skew instead of silently replacing it."""
    result = dict(row)
    try:
        received = datetime.fromisoformat(row["received_at"].replace("Z", "+00:00"))
        published = datetime.fromisoformat(row["published_at"].replace("Z", "+00:00"))
        result["ingestion_latency_seconds"] = (received - published).total_seconds()
    except (KeyError, ValueError, TypeError, AttributeError):
        result["ingestion_latency_seconds"] = None
    # Original provider payload stays in storage, not in public feed responses.
    result.pop("raw_data", None)
    return result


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
