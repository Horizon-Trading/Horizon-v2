"""In-process counters for database (PostgREST) requests.

Counts every request the shared Supabase client makes, by operation
(table or rpc, HTTP method), and logs one structured summary per window.
Nothing is written to the database, so measuring adds no database load.
"""
import logging
import threading
import time
from collections import deque

import httpx

logger = logging.getLogger(__name__)
_lock = threading.Lock()
_window_started = time.monotonic()
_stats: dict[str, dict[str, float]] = {}
# Recent database-side failures (5xx, 429, timeouts, connection errors),
# used to shed nonessential work while the database is struggling.
DEGRADED_WINDOW_SECONDS = 120
DEGRADED_FAILURES = 3
_failures: deque[float] = deque(maxlen=64)
_degraded = False


def operation_name(request: httpx.Request) -> str:
    # /rest/v1/news_events -> news_events, /rest/v1/rpc/pending_snapshot_events -> rpc.pending_snapshot_events
    path = request.url.path.split("/rest/v1/", 1)[-1].strip("/") or "root"
    return path.replace("/", ".") + ":" + request.method


def record(operation: str, seconds: float, failed: bool, overloaded: bool = False) -> None:
    with _lock:
        if overloaded:
            _failures.append(time.monotonic())
        stats = _stats.setdefault(operation, {"count": 0, "errors": 0, "total_ms": 0.0, "max_ms": 0.0})
        stats["count"] += 1
        stats["errors"] += int(failed)
        stats["total_ms"] += seconds * 1000
        stats["max_ms"] = max(stats["max_ms"], seconds * 1000)


def install(client) -> None:
    """Measure every request of a Supabase client's PostgREST HTTP session,
    including connection failures and timeouts (which never produce a
    response). Idempotent."""
    session = client.postgrest.session
    if getattr(session.send, "horizon_measured", False):
        return
    send = session.send

    def measured_send(request: httpx.Request, *args, **kwargs):
        started = time.perf_counter()
        try:
            response = send(request, *args, **kwargs)
        except Exception:
            record(operation_name(request), time.perf_counter() - started, True, overloaded=True)
            raise
        status = response.status_code
        record(operation_name(request), time.perf_counter() - started, status >= 400,
               overloaded=status >= 500 or status == 429)
        return response

    measured_send.horizon_measured = True  # type: ignore[attr-defined]
    session.send = measured_send


def degraded() -> bool:
    """True while recent requests show the database failing or overloaded.

    Logs once when the state changes. Nonessential work checks this and
    steps aside; ingestion, recovery of snapshots/signals and trading
    safety never do.
    """
    global _degraded
    with _lock:
        cutoff = time.monotonic() - DEGRADED_WINDOW_SECONDS
        recent = sum(1 for at in _failures if at >= cutoff)
        now_degraded = recent >= DEGRADED_FAILURES
        changed, _degraded = now_degraded != _degraded, now_degraded
    if changed:
        (logger.warning if now_degraded else logger.info)(
            "Database degraded=%s recent_failures=%s; nonessential work %s",
            now_degraded, recent, "paused" if now_degraded else "resumed")
    return now_degraded


def take_summary() -> dict:
    """Return and reset the counters for the current window."""
    global _window_started
    with _lock:
        now = time.monotonic()
        operations = {
            name: {"count": int(s["count"]), "errors": int(s["errors"]),
                   "avg_ms": round(s["total_ms"] / s["count"], 1), "max_ms": round(s["max_ms"], 1)}
            for name, s in sorted(_stats.items())
        }
        summary = {"window_seconds": round(now - _window_started, 1),
                   "requests": sum(o["count"] for o in operations.values()),
                   "errors": sum(o["errors"] for o in operations.values()),
                   "operations": operations}
        _stats.clear()
        _window_started = now
    return summary


def log_summary() -> dict:
    summary = take_summary()
    logger.info("Database operations requests=%s errors=%s window_seconds=%s",
                summary["requests"], summary["errors"], summary["window_seconds"],
                extra={"metrics": summary})
    return summary
