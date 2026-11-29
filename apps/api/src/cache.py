"""Short-lived in-process cache for read-only dashboard responses.

Dashboards in several tabs (or several viewers) poll the same feeds; within
the TTL they share one database read. Only display data goes through here:
workers make trading decisions from the database directly, never from this
API, so cached values cannot influence orders.
"""
from concurrent.futures import Future
from threading import Lock
from time import monotonic
from typing import Callable, Hashable, TypeVar

T = TypeVar("T")
MAX_ENTRIES = 256
_entries: dict[Hashable, tuple[float, object]] = {}
_pending: dict[Hashable, Future] = {}
_lock = Lock()


def ttl_seconds() -> float:
    from .config import settings
    return float(getattr(settings, "api_cache_seconds", 0))


def cached(key: Hashable, compute: Callable[[], T], ttl: float | None = None) -> T:
    """Return a fresh cached value, or compute it once for all concurrent callers.

    Identical requests that arrive while the first is still querying wait
    for its result instead of issuing their own (also when ttl is 0).
    """
    ttl = ttl_seconds() if ttl is None else ttl
    now = monotonic()
    with _lock:
        entry = _entries.get(key)
        if ttl > 0 and entry and entry[0] > now:
            return entry[1]  # type: ignore[return-value]
        pending = _pending.get(key)
        leader = pending is None
        if leader:
            pending = _pending[key] = Future()
    if not leader:
        return pending.result()  # re-raises the leader's error
    try:
        value = compute()
    except BaseException as exc:  # errors propagate and are never cached
        with _lock:
            _pending.pop(key, None)
        pending.set_exception(exc)
        raise
    with _lock:
        _pending.pop(key, None)
        if ttl > 0:
            if len(_entries) >= MAX_ENTRIES:
                for stale in [k for k, (expires, _) in _entries.items() if expires <= now] or [next(iter(_entries))]:
                    _entries.pop(stale, None)
            _entries[key] = (now + ttl, value)
    pending.set_result(value)
    return value


def clear() -> None:
    with _lock:
        _entries.clear()
