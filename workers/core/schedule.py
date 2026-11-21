import asyncio
import logging

from core.retry import backoff_delay, is_transient_failure
from core.runtime import run_exclusive

logger = logging.getLogger(__name__)


async def run_periodic(name, cycle, interval_seconds, backoff_max_seconds):
    """Run a blocking cycle forever without overlap, backing off on outages.

    `interval_seconds` may be a callable so settings can vary between cycles.
    """
    failures = 0
    while True:
        try:
            await asyncio.to_thread(run_exclusive, name, cycle)
            failures = 0
        except Exception as exc:
            failures = failures + 1 if is_transient_failure(exc) else 0
            logger.warning("Periodic operation failed operation=%s error=%s consecutive_transient=%s",
                           name, type(exc).__name__, failures)
        # Evaluated after the cycle so adaptive schedules see its outcome.
        interval = interval_seconds() if callable(interval_seconds) else interval_seconds
        await asyncio.sleep(backoff_delay(failures, interval, max(interval, backoff_max_seconds)))
