"""In-process counters for database (PostgREST) requests.

Counts every request the shared Supabase client makes, by operation
(table or rpc, HTTP method), and logs one structured summary per window.
Nothing is written to the database, so measuring adds no database load.
"""
import logging
import threading
import time

import httpx

logger = logging.getLogger(__name__)
_lock = threading.Lock()
_window_started = time.monotonic()
_stats: dict[str, dict[str, float]] = {}


def operation_name(request: httpx.Request) -> str:
    # /rest/v1/news_events -> news_events, /rest/v1/rpc/pending_snapshot_events -> rpc.pending_snapshot_events
    path = request.url.path.split("/rest/v1/", 1)[-1].strip("/") or "root"
    return path.replace("/", ".") + ":" + request.method


def record(operation: str, seconds: float, failed: bool) -> None:
    with _lock:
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
            record(operation_name(request), time.perf_counter() - started, True)
            raise
        record(operation_name(request), time.perf_counter() - started, response.status_code >= 400)
        return response

    measured_send.horizon_measured = True  # type: ignore[attr-defined]
    session.send = measured_send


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
