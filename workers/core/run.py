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


def recovery_cycle():
    recover_snapshots(settings.recovery_batch_size)
    recover_features(settings.recovery_batch_size)
    record_status("recovery", "ok")


async def recover_pending():
    await run_periodic("recovery", recovery_cycle, settings.recovery_interval_seconds,
                       settings.failure_backoff_max_seconds)


async def report_portfolio():
    # Reporting has its own schedule so broker/database latency here never
    # delays the trading cycle. capture_portfolio enforces open/closed spacing
    # in memory, so the one-minute tick costs no database requests.
    await run_periodic("portfolio", capture_portfolio, 60, settings.failure_backoff_max_seconds)


async def main():
    recovery = asyncio.create_task(recover_pending())
    trading = asyncio.create_task(run_trader())
    portfolio = asyncio.create_task(report_portfolio())
    background = (recovery, trading, portfolio)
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
