from datetime import datetime, timezone
from decimal import Decimal
import logging
import time
from config import settings
from news.repository import supabase
from postgrest.exceptions import APIError

logger = logging.getLogger(__name__)
TERMINAL = {"filled", "canceled", "expired", "rejected"}
# Fields reconciliation, submission and exit management read.
ORDER_COLUMNS = ("id,signal_id,entry_order_id,client_order_id,broker_order_id,ticker,purpose,side,"
                 "quantity,limit_price,status,filled_quantity,filled_avg_price,exposure_closed,"
                 "submission_attempts,error,strategy_version")


def reserve_order(signal_id: str, ticker: str, quantity: int | Decimal, reason: str,
                  entry_order_id: str | None = None, attempt: int = 0,
                  limit_price: Decimal | None = None, strategy_version: str | None = None,
                  reference_price: float | None = None) -> dict | None:
    purpose = "exit" if entry_order_id else "entry"
    client_id = f"hzn-{purpose}-{entry_order_id or signal_id}" + (f"-{attempt}" if entry_order_id else "")
    row = {"signal_id": signal_id, "ticker": ticker, "quantity": str(quantity),
           "purpose": purpose, "side": "sell" if entry_order_id else "buy",
           "entry_order_id": entry_order_id, "reason": reason, "client_order_id": client_id,
           "limit_price": str(limit_price) if limit_price is not None else None,
           "strategy_version": strategy_version, "reference_price": reference_price}
    # The paper broker charges nothing, so any fee is our own assumption.
    if settings.modeled_fee_per_order is not None:
        row.update(fee=settings.modeled_fee_per_order, fee_source="modeled")
    try:
        return supabase.table("orders").insert(row).execute().data[0]
    except APIError as exc:
        if exc.code != "23505":
            raise
        existing = supabase.table("orders").select(ORDER_COLUMNS).eq("client_order_id", client_id).execute().data
        return existing[0] if existing else None


def apply_broker_order(local: dict, broker: dict) -> None:
    if (broker["client_order_id"] != local["client_order_id"] or broker["symbol"] != local["ticker"]
            or broker["side"] != local["side"]):
        raise ValueError("Broker order does not match local intent")
    quantity = Decimal(str(broker["filled_qty"]))
    price = Decimal(str(broker.get("filled_avg_price") or 0))
    if not quantity.is_finite() or quantity < 0 or not price.is_finite() or (quantity > 0 and price <= 0):
        raise ValueError("Invalid broker fill values")
    supabase.rpc("apply_paper_order_state", {
        "local_order_id": local["id"], "broker_id": broker["id"],
        "broker_status": broker["status"], "cumulative_quantity": broker["filled_qty"],
        "average_price": broker.get("filled_avg_price"), "broker_timestamp": broker["updated_at"],
    }).execute()


def record_error(order_id: str, error: str, previous: str | None = None) -> None:
    if error == previous:
        return  # the same failure repeating every cycle needs no rewrite
    supabase.table("orders").update({"error": error}).eq("id", order_id).execute()


def tracked_orders() -> list[dict]:
    # Filled entry orders remain tracked until their exposure is closed.
    return (supabase.table("orders").select(ORDER_COLUMNS).eq("exposure_closed", False)
            .order("created_at").order("id").limit(500).execute().data)


# These only say that time passed, so they never replace a reason already known.
AGED_OUT = {"news_too_old", "price_too_old"}
BULK_INTERVAL_SECONDS = 300
_recorded: dict[str, str] = {}
_bulk_recorded: dict[str, float] = {}


def record_skips(skips: dict[str, str]) -> None:
    """Store why recent signals were not ordered; unchanged reasons are not rewritten.

    A failure is logged only: bookkeeping must never stop trading or exits.
    """
    global _recorded
    known = {signal: reason for signal, reason in _recorded.items() if signal in skips}
    changed = {signal: reason for signal, reason in skips.items()
               if known.get(signal) != reason and not (signal in known and reason in AGED_OUT)}
    try:
        for aged in (True, False):
            rows = [{"signal_id": signal, "reason": reason, "decided_at": datetime.now(timezone.utc).isoformat()}
                    for signal, reason in changed.items() if (reason in AGED_OUT) == aged]
            if rows:
                supabase.table("trade_skips").upsert(rows, on_conflict="signal_id", ignore_duplicates=aged).execute()
    except Exception as exc:
        logger.warning("Skip reasons not saved error=%s", type(exc).__name__)
        changed = {}
    _recorded = {**known, **changed}


def record_bulk_skips(reason: str, since: datetime) -> None:
    """Record one reason for every recent signal without an order or a reason."""
    now = time.monotonic()
    if now < _bulk_recorded.get(reason, 0):
        return
    try:
        supabase.rpc("record_trade_skips", {"skip_reason": reason, "since": since.isoformat()}).execute()
        _bulk_recorded[reason] = now + BULK_INTERVAL_SECONDS
    except Exception as exc:
        logger.warning("Skip reasons not saved error=%s", type(exc).__name__)
