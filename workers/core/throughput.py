"""Worker throughput counters, logged once per heartbeat window.

Counts pipeline stages (articles, events, snapshots, signals) and cycles so
a log line shows whether the worker keeps up, without any database writes.
"""
import threading
from collections import Counter

_lock = threading.Lock()
_counts: Counter[str] = Counter()


def count(name: str, amount: int = 1) -> None:
    with _lock:
        _counts[name] += amount


def take() -> dict[str, int]:
    """Return and reset the counts for the current window."""
    with _lock:
        snapshot = dict(sorted(_counts.items()))
        _counts.clear()
    return snapshot
