import random
import time
import httpx
from postgrest.exceptions import APIError

# PostgreSQL classes that indicate an overloaded or unreachable database:
# 08 connection, 53 insufficient resources, 57 operator intervention
# (statement timeout / cancel / shutdown), 40001/40P01 serialization/deadlock.
TRANSIENT_SQLSTATE_PREFIXES = ("08", "53", "57", "40001", "40P01")
TRANSIENT_HTTP_STATUS = {408, 429, 500, 502, 503, 504, 520, 522, 524}


def is_transient_failure(exc: BaseException) -> bool:
    """True for connection failures, timeouts and resource exhaustion."""
    if isinstance(exc, (httpx.TransportError, TimeoutError, ConnectionError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in TRANSIENT_HTTP_STATUS
    if isinstance(exc, APIError):
        code = str(exc.code or "")
        if code.startswith(TRANSIENT_SQLSTATE_PREFIXES):
            return True
        # PostgREST reports gateway/connection failures with PGRST0xx codes.
        return code.startswith("PGRST0")
    return False


def backoff_delay(failures: int, base: float, maximum: float, rng=None) -> float:
    """Bounded exponential delay with jitter in [50%, 100%] of the step."""
    if failures <= 0:
        return base
    step = min(maximum, base * 2 ** min(failures, 16))
    return step * (0.5 + (rng or random.random)() / 2)


def retry_persistence(operation):
    """Retry only idempotent persistence, never broker order submissions.

    While the database is already marked degraded, make a single attempt:
    retrying every write of a news burst against a failing database would
    multiply its load (a retry storm) without improving the outcome.
    """
    from core import db_metrics

    for attempt in range(3):
        try:
            return operation()
        except Exception as exc:
            if attempt == 2 or not is_transient_failure(exc) or db_metrics.degraded():
                raise
            time.sleep(backoff_delay(attempt + 1, 0.5, 4))
