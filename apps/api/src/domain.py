from datetime import datetime

# Public news event fields. Never includes raw_data (the provider payload).
NEWS_COLUMNS = ("id,provider,provider_event_id,article_id,ticker,title,url,published_at,received_at,"
                "source,author,event_type,summary,created_at,snapshot_attempts,snapshot_error")
SNAPSHOT_COLUMNS = ("id,news_event_id,ticker,price,volume,relative_volume,market_cap,float_shares,captured_at,"
                    "price_observed_at,price_change,market_adjusted_return,volatility,feature_data")
# Nested resources for joined signal reads: no provider payloads, no
# recovery bookkeeping columns.
SIGNAL_RELATIONS = (f"news_event:news_events({NEWS_COLUMNS}),"
                    f"market_snapshot:market_snapshots!signals_market_snapshot_id_fkey({SNAPSHOT_COLUMNS})")
# Lightweight feed shape: no analysis JSON, feature history or article text.
SIGNAL_SUMMARY_COLUMNS = ("id,news_event_id,market_snapshot_id,ticker,score,confidence,expected_return,"
                          "probability_profit,model_version,created_at,updated_at,"
                          "news_event:news_events(id,provider,ticker,title,published_at),"
                          "market_snapshot:market_snapshots!signals_market_snapshot_id_fkey"
                          "(id,price,volume,relative_volume,captured_at)")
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
