import asyncio
import logging

from config import settings
from news.stream import stream_news
from news.process import process_news, recover_snapshots
from trader.trader import run_trader
from core.runtime import configure_logging, record_status, run_exclusive
from core.recovery import recover_features
from core.retry import backoff_delay, is_transient_failure


def recovery_cycle():
    recover_snapshots()
    recover_features()
    record_status("recovery", "ok")


async def recover_pending():
    failures = 0
    while True:
        try:
            await asyncio.to_thread(run_exclusive, "recovery", recovery_cycle)
            failures = 0
        except Exception as exc:
            failures = failures + 1 if is_transient_failure(exc) else 0
            logging.getLogger(__name__).warning(
                "Recovery scan failed error=%s consecutive_transient=%s",
                type(exc).__name__, failures,
            )
        await asyncio.sleep(backoff_delay(
            failures, settings.recovery_interval_seconds,
            max(settings.recovery_interval_seconds, settings.failure_backoff_max_seconds),
        ))


async def main():
    recovery = asyncio.create_task(recover_pending())
    trading = asyncio.create_task(run_trader())
    try:
        async for article in stream_news():
            await asyncio.to_thread(process_news, article)
    finally:
        recovery.cancel()
        trading.cancel()
        await asyncio.gather(recovery, trading, return_exceptions=True)


if __name__ == "__main__":
    configure_logging(settings.log_level)
    asyncio.run(main())
