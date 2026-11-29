from datetime import datetime, timezone
import json
import logging
import threading
import time


class JsonFormatter(logging.Formatter):
    def format(self, record):
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Structured measurements passed with extra={"metrics": {...}}.
        if isinstance(getattr(record, "metrics", None), dict):
            entry["metrics"] = record.metrics
        return json.dumps(entry)


def configure_logging(level):
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=level, handlers=[handler], force=True)
    logging.getLogger("httpx").setLevel(logging.WARNING)


_written: dict[str, tuple[str, str | None, float]] = {}
_written_lock = threading.Lock()


def _status_due(component, status, error, now):
    previous = _written.get(component)
    if previous is None or previous[:2] != (status, error):
        return True
    from config import settings

    return now - previous[2] >= settings.heartbeat_interval_seconds


def record_status(component, status, error=None):
    """Write status changes immediately; repeat unchanged heartbeats sparingly."""
    from news.repository import supabase

    now = time.monotonic()
    with _written_lock:
        if not _status_due(component, status, error, now):
            return
    try:
        supabase.table("worker_status").upsert(
            {
                "component": component,
                "status": status,
                "error": error,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        ).execute()
        with _written_lock:
            _written[component] = (status, error, now)
    except Exception as exc:
        logging.getLogger(__name__).warning(
            "Status write failed error=%s", type(exc).__name__
        )


_running: set[str] = set()
_running_lock = threading.Lock()


def run_exclusive(name, operation):
    """Run a recurring operation unless an earlier run is still in progress.

    A cycle abandoned by a cancelled await keeps running in its thread; a new
    cycle must not stack another database workload on top of it.
    Returns False when skipped.
    """
    with _running_lock:
        if name in _running:
            logging.getLogger(__name__).warning("Skipping overlapping operation=%s", name)
            return False
        _running.add(name)
    try:
        operation()
        from core import throughput
        throughput.count("cycles." + name)
        return True
    finally:
        with _running_lock:
            _running.discard(name)
