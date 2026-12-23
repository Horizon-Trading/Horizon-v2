import asyncio
import logging

from config import settings
from news.gaps import progress
from news.stream import stream_news
from news.process import process_news, recover_snapshots
from trader.trader import run_trader
from trader.portfolio import capture_portfolio
from core.runtime import configure_logging, record_status
from core.recovery import recover_features
from core.schedule import run_periodic
from alerts.delivery import deliver_due
from market_data.benchmark import update_benchmark
from signals.outcomes import measure_outcomes
from core import db_metrics, throughput
from news.repository import supabase

logger = logging.getLogger(__name__)


_recovery_found_work = False


def recovery_cycle():
    global _recovery_found_work
    batch = settings.recovery_batch_size
    # Historical features only enrich scores; they can be suspended under load.
    run_features = settings.feature_recovery_enabled and not db_metrics.degraded()
    features = recover_features(batch) if run_features else 0
    due = {**recover_snapshots(batch), "features": features}
    _recovery_found_work = any(due.values())
    # A full batch means more work is waiting than one cycle handles.
    saturated = sorted(queue for queue, count in due.items() if count >= batch)
    log = logger.warning if saturated else logger.info
    log("Recovery cycle due_snapshots=%s due_signals=%s due_features=%s saturated=%s",
        due["snapshots"], due["signals"], due["features"], ",".join(saturated) or "none",
        extra={"metrics": {"recovery_due": due, "batch_size": batch, "saturated": saturated}})
    record_status("recovery", "ok")


def recovery_interval() -> int:
    # Drain a real backlog quickly; stay quiet when the queues are empty.
    if _recovery_found_work:
        return min(settings.recovery_busy_interval_seconds, settings.recovery_interval_seconds)
    return settings.recovery_interval_seconds


async def recover_pending():
    await run_periodic("recovery", recovery_cycle, recovery_interval,
                       settings.failure_backoff_max_seconds)


async def track_feed():
    # Saves the checkpoint and fills gaps left by disconnects and failed writes.
    await run_periodic("news_feed", progress.tick, settings.news_feed_check_seconds,
                       settings.failure_backoff_max_seconds)


async def report_portfolio():
    # Reporting has its own schedule so broker/database latency here never
    # delays the trading cycle. capture_portfolio enforces open/closed spacing
    # in memory, so the one-minute tick costs no database requests.
    if not settings.portfolio_capture_enabled:
        logger.warning("Portfolio capture suspended by PORTFOLIO_CAPTURE_ENABLED=false")
        return
    await run_periodic("portfolio", portfolio_cycle, 60, settings.failure_backoff_max_seconds)


def portfolio_cycle():
    # Reporting is nonessential: skip it while the database is failing.
    if not db_metrics.degraded():
        capture_portfolio()


async def track_outcomes():
    if not settings.outcome_tracking_enabled:
        logger.warning("Signal outcomes and benchmark prices suspended by OUTCOME_TRACKING_ENABLED=false")
        return
    # Separate schedules, so a failure in one does not hold up the other.
    await asyncio.gather(*(
        run_periodic(name, cycle, settings.outcome_interval_seconds, settings.failure_backoff_max_seconds)
        for name, cycle in (("outcomes", outcome_cycle), ("benchmark", benchmark_cycle))))


def outcome_cycle():
    if not db_metrics.degraded():
        measure_outcomes()


def benchmark_cycle():
    if not db_metrics.degraded():
        update_benchmark()


async def deliver_alerts():
    if not settings.alert_delivery_enabled:
        logger.info("Alert delivery is off (ALERT_DELIVERY_ENABLED=false)")
        return
    await run_periodic("alerts", deliver_due, settings.alert_interval_seconds, settings.failure_backoff_max_seconds)


def log_throughput():
    counts = throughput.take()
    logger.info("Worker throughput %s", " ".join(f"{k}={v}" for k, v in counts.items()) or "idle",
                extra={"metrics": {"throughput": counts, "window_seconds": settings.heartbeat_interval_seconds}})
    return counts


async def report_metrics():
    while True:
        await asyncio.sleep(settings.heartbeat_interval_seconds)
        db_metrics.log_summary()
        log_throughput()


async def main():
    db_metrics.install(supabase)
    recovery = asyncio.create_task(recover_pending())
    feed = asyncio.create_task(track_feed())
    trading = asyncio.create_task(run_trader())
    portfolio = asyncio.create_task(report_portfolio())
    outcomes = asyncio.create_task(track_outcomes())
    alerts = asyncio.create_task(deliver_alerts())
    metrics = asyncio.create_task(report_metrics())
    background = (recovery, feed, trading, portfolio, outcomes, alerts, metrics)
    try:
        async for article in stream_news():
            progress.processing(article)
            stored = await asyncio.to_thread(process_news, article)
            progress.processed(article, stored)
    finally:
        for task in background:
            task.cancel()
        await asyncio.gather(*background, return_exceptions=True)


if __name__ == "__main__":
    configure_logging(settings.log_level)
    asyncio.run(main())
