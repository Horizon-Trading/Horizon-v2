import asyncio
import logging

from config import settings
from news.stream import stream_news
from news.process import process_news, recover_snapshots
from trader.trader import run_trader
from trader.portfolio import capture_portfolio
from core.runtime import configure_logging, record_status
from core.recovery import recover_features
from core.schedule import run_periodic
from core import db_metrics
from news.repository import supabase


_recovery_found_work = False


def recovery_cycle():
    global _recovery_found_work
    due = recover_snapshots(settings.recovery_batch_size)
    due += recover_features(settings.recovery_batch_size)
    _recovery_found_work = due > 0
    record_status("recovery", "ok")


def recovery_interval() -> int:
    # Drain a real backlog quickly; stay quiet when the queues are empty.
    if _recovery_found_work:
        return min(settings.recovery_busy_interval_seconds, settings.recovery_interval_seconds)
    return settings.recovery_interval_seconds


async def recover_pending():
    await run_periodic("recovery", recovery_cycle, recovery_interval,
                       settings.failure_backoff_max_seconds)


async def report_portfolio():
    # Reporting has its own schedule so broker/database latency here never
    # delays the trading cycle. capture_portfolio enforces open/closed spacing
    # in memory, so the one-minute tick costs no database requests.
    await run_periodic("portfolio", capture_portfolio, 60, settings.failure_backoff_max_seconds)


async def report_database_metrics():
    while True:
        await asyncio.sleep(settings.heartbeat_interval_seconds)
        db_metrics.log_summary()


async def main():
    db_metrics.install(supabase)
    recovery = asyncio.create_task(recover_pending())
    trading = asyncio.create_task(run_trader())
    portfolio = asyncio.create_task(report_portfolio())
    metrics = asyncio.create_task(report_database_metrics())
    background = (recovery, trading, portfolio, metrics)
    try:
        async for article in stream_news():
            await asyncio.to_thread(process_news, article)
    finally:
        for task in background:
            task.cancel()
        await asyncio.gather(*background, return_exceptions=True)


if __name__ == "__main__":
    configure_logging(settings.log_level)
    asyncio.run(main())
