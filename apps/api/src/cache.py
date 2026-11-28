"""Short-lived in-process cache for read-only dashboard responses.

Dashboards in several tabs (or several viewers) poll the same feeds; within
the TTL they share one database read. Only display data goes through here:
workers make trading decisions from the database directly, never from this
API, so cached values cannot influence orders.
"""
from threading import Lock
from time import monotonic
from typing import Callable, Hashable, TypeVar

T = TypeVar("T")
MAX_ENTRIES = 256
_entries: dict[Hashable, tuple[float, object]] = {}
_lock = Lock()


def ttl_seconds() -> float:
    from .config import settings
    return float(getattr(settings, "api_cache_seconds", 0))


def cached(key: Hashable, compute: Callable[[], T], ttl: float | None = None) -> T:
    ttl = ttl_seconds() if ttl is None else ttl
    if ttl <= 0:
        return compute()
    now = monotonic()
    with _lock:
        entry = _entries.get(key)
        if entry and entry[0] > now:
            return entry[1]  # type: ignore[return-value]
    value = compute()  # errors propagate and are never cached
    with _lock:
        if len(_entries) >= MAX_ENTRIES:
            for stale in [k for k, (expires, _) in _entries.items() if expires <= now] or [next(iter(_entries))]:
                _entries.pop(stale, None)
        _entries[key] = (now + ttl, value)
    return value


def clear() -> None:
    with _lock:
        _entries.clear()
