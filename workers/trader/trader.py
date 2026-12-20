"""Single-process, long-only paper coordinator with independent risk checks."""

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_UP
import logging
import time

from config import settings
from market_data.market_data import get_latest_quote
from . import broker
from .decisions import age_seconds, exit_reason, order_quantity, skip_reason
from .reconcile import reconcile_orders, send_reserved_order
from .repository import ORDER_COLUMNS, TERMINAL, record_bulk_skips, record_skips, reserve_order, supabase
from core.runtime import record_status, run_exclusive
from core.retry import backoff_delay, is_transient_failure

logger = logging.getLogger(__name__)
# Only the fields entry qualification reads; analysis JSON is reduced to its
# direction instead of transferring simulation histograms every cycle.
JOIN = ("id,ticker,score,probability_profit,expected_return,model_version,strategy_version,created_at,"
        "direction:analysis->>direction,"
        "news_event:news_events(provider,source,published_at,recovered),"
        "market_snapshot:market_snapshots!signals_market_snapshot_id_fkey(price_observed_at)")
POSITION_COLUMNS = "entry_order_id,ticker,quantity,avg_entry_price,opened_at"


MAX_CANDIDATES = 50


def fresh_quote(ticker: str, now: datetime) -> dict | None:
    quote = get_latest_quote(ticker)
    age = age_seconds(quote["observed_at"], datetime.now(timezone.utc))
    return quote if age is not None and age <= settings.max_quote_age_seconds else None


_disabled_idle_until = 0.0


def trading_cycle() -> None:
    global _disabled_idle_until
    if not settings.paper_trading_enabled and time.monotonic() < _disabled_idle_until:
        return
    tracked = reconcile_orders()
    now = datetime.now(timezone.utc)
    if not settings.paper_trading_enabled:
        # Two idle periods back, so no signal is missed between checks.
        record_bulk_skips("trading_disabled", now - timedelta(seconds=2 * settings.portfolio_closed_interval_seconds))
        # Disabled workers create no orders, so with nothing left to reconcile
        # only an occasional recheck is needed instead of a query every cycle.
        if tracked == 0:
            _disabled_idle_until = time.monotonic() + settings.portfolio_closed_interval_seconds
        return
    clock = broker.request("GET", "/clock")
    cutoff = now - timedelta(seconds=settings.max_signal_age_seconds)
    if not clock["is_open"]:
        record_bulk_skips("market_closed", cutoff)
        return
    account = broker.request("GET", "/account")
    remote_positions = {
        row["symbol"]: row for row in broker.request("GET", "/positions")
    }
    open_orders = broker.request(
        "GET", "/orders", params={"status": "open", "limit": 500}
    )
    # Refuse new entries if the bounded broker list may be truncated.
    can_enter = len(open_orders) < 500
    occupied = set(remote_positions) | {row["symbol"] for row in open_orders}
    positions = supabase.table("positions").select(POSITION_COLUMNS).gt("quantity", 0).execute().data
    # One query for every open position's entry and exit orders instead of
    # two per position.
    exits_by_entry: dict[str, list[dict]] = {}
    entries_by_id: dict[str, dict] = {}
    if positions:
        ids = ",".join(sorted({row["entry_order_id"] for row in positions}))
        for row in (supabase.table("orders").select(ORDER_COLUMNS)
                    .or_(f"id.in.({ids}),entry_order_id.in.({ids})").execute().data):
            if row["purpose"] == "exit":
                exits_by_entry.setdefault(row["entry_order_id"], []).append(row)
            else:
                entries_by_id[row["id"]] = row
    for position in positions:
        try:
            ticker = position["ticker"]
            remote = remote_positions.get(ticker)
            if not remote or Decimal(str(remote["qty"])) != Decimal(
                str(position["quantity"])
            ):
                logger.warning(
                    "Position mismatch; automatic exit deferred ticker=%s", ticker
                )
                can_enter = False
                continue
            exits = exits_by_entry.get(position["entry_order_id"], [])
            active_exit = next(
                (row for row in exits if row["status"] not in TERMINAL), None
            )
            if active_exit:
                send_reserved_order(active_exit)
                continue
            quote = fresh_quote(ticker, now)
            reason = exit_reason(
                position, quote["price"] if quote else float("nan"), now, settings
            )
            if not reason:
                continue
            entry = entries_by_id.get(position["entry_order_id"])
            if entry is None:
                raise ValueError("Entry order missing for open position")
            if entry["status"] not in TERMINAL:
                # Wait for confirmed cancellation before selling a partial entry.
                if entry["broker_order_id"]:
                    broker.request("DELETE", "/orders/" + entry["broker_order_id"])
                continue
            intent = reserve_order(
                entry["signal_id"],
                ticker,
                Decimal(str(position["quantity"])),
                reason,
                entry["id"],
                len(exits),
                strategy_version=entry.get("strategy_version"),
                reference_price=quote["price"] if quote else None,
            )
            if intent:
                send_reserved_order(intent)
        except Exception as exc:
            can_enter = False
            logger.warning(
                "Exit processing failed ticker=%s error=%s",
                position["ticker"],
                type(exc).__name__,
            )
    if not can_enter:
        record_bulk_skips("entries_paused", cutoff)
        return
    intents = (
        supabase.table("orders")
        .select(ORDER_COLUMNS)
        .eq("purpose", "entry")
        .eq("exposure_closed", False)
        .execute()
        .data
    )
    live = [row for row in intents if row["status"] not in TERMINAL and row.get("broker_order_id")]
    published: dict[str, str | None] = {}
    if live:
        # One lookup for every live entry's originating news time.
        for row in (supabase.table("signals").select("id,news_event:news_events(published_at)")
                    .in_("id", sorted({row["signal_id"] for row in live})).execute().data):
            published[row["id"]] = (row.get("news_event") or {}).get("published_at")
    for intent in live:
        age = age_seconds(published.get(intent["signal_id"]), now)
        if age is None or age > settings.max_signal_age_seconds:
            broker.request("DELETE", "/orders/" + intent["broker_order_id"])
    occupied.update(row["ticker"] for row in intents)
    signals = (
        supabase.table("signals")
        .select(JOIN)
        .gte("created_at", cutoff.isoformat())
        .order("score", desc=True)
        .limit(MAX_CANDIDATES)
        .execute()
        .data
    )
    skips: dict[str, str] = {}
    for signal in signals:
        signal["analysis"] = {"direction": signal.pop("direction", None)}
        try:
            reason = skip_reason(signal, now, settings)
            if reason:
                skips[signal["id"]] = reason
                continue
            ticker = signal["ticker"]
            existing = next(
                (row for row in intents if row["signal_id"] == signal["id"]), None
            )
            if existing and existing["status"] == "pending_submit":
                # Recheck the current account and quote before retrying an unknown submission.
                quote = fresh_quote(ticker, now)
                if quote and order_quantity(
                    broker.request("GET", "/account"),
                    float(existing.get("limit_price") or quote["price"]),
                    settings,
                ) >= Decimal(str(existing["quantity"])):
                    send_reserved_order(existing)
                continue
            if existing:
                continue
            if ticker in occupied:
                skips[signal["id"]] = "ticker_in_use"
                continue
            if len(occupied) >= settings.max_open_positions:
                skips[signal["id"]] = "position_limit"
                continue
            asset = broker.request("GET", "/assets/" + ticker)
            if (
                not asset.get("tradable")
                or asset.get("status") != "active"
                or asset.get("class") != "us_equity"
            ):
                skips[signal["id"]] = "not_tradable"
                continue
            quote = fresh_quote(ticker, now)
            if not quote:
                skips[signal["id"]] = "no_fresh_quote"
                continue
            # Refresh cash/buying power so sequential orders do not reuse a stale budget.
            account = broker.request("GET", "/account")
            limit_price = (Decimal(str(quote["price"])) * Decimal("1.01")).quantize(
                Decimal(".01"), rounding=ROUND_UP
            )
            quantity = order_quantity(account, float(limit_price), settings)
            if quantity <= 0:
                skips[signal["id"]] = "budget_too_small"
                continue
            intent = reserve_order(
                signal["id"],
                ticker,
                quantity,
                "qualifying_signal",
                limit_price=limit_price,
                strategy_version=signal.get("strategy_version"),
                reference_price=quote["price"],
            )
            if intent:
                occupied.add(ticker)
                send_reserved_order(intent)
        except Exception as exc:
            logger.warning(
                "Entry processing failed ticker=%s error=%s",
                signal["ticker"],
                type(exc).__name__,
            )
            skips[signal["id"]] = "check_failed"
    record_skips(skips)
    if len(signals) == MAX_CANDIDATES:
        record_bulk_skips("lower_ranked", cutoff)


async def run_trader():
    failures = 0
    while True:
        try:
            if await asyncio.to_thread(run_exclusive, "trading", trading_cycle):
                await asyncio.to_thread(
                    record_status,
                    "paper_trader",
                    "enabled" if settings.paper_trading_enabled else "disabled",
                )
            failures = 0
        except Exception as exc:
            failures = failures + 1 if is_transient_failure(exc) else 0
            logger.error("Trading cycle failed error=%s consecutive_transient=%s",
                         type(exc).__name__, failures)
            await asyncio.to_thread(
                record_status, "paper_trader", "error", type(exc).__name__
            )
        # Trading backs off less aggressively so exits resume quickly.
        await asyncio.sleep(backoff_delay(
            failures, settings.trading_interval_seconds,
            min(300, max(settings.trading_interval_seconds, settings.failure_backoff_max_seconds)),
        ))


if __name__ == "__main__":
    logging.basicConfig(level=settings.log_level)
    trading_cycle()
