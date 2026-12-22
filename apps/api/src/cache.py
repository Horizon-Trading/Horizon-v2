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

import httpx
from fastapi import Response
from postgrest.exceptions import APIError

T = TypeVar("T")
MAX_ENTRIES = 256
# During a database incident, serve the last good response for this long
# (marked stale) instead of an error page.
STALE_SECONDS = 600
DEPENDENCY_ERRORS = (APIError, httpx.HTTPError)
_entries: dict[Hashable, tuple[float, object]] = {}
_pending: dict[Hashable, Future] = {}
_lock = Lock()


def ttl_seconds() -> float:
    from .config import settings
    return float(getattr(settings, "api_cache_seconds", 0))


def _serve_stale(key: Hashable, now: float, response: Response | None):
    with _lock:
        entry = _entries.get(key)
    if entry is None or now - entry[0] > STALE_SECONDS:
        return None
    if response is not None:
        response.headers["X-Data-Stale"] = "true"
        response.headers["X-Data-Age-Seconds"] = str(int(now - entry[0]))
    return entry


def cached(key: Hashable, compute: Callable[[], T], ttl: float | None = None,
           response: Response | None = None) -> T:
    """Return a fresh cached value, or compute it once for all concurrent callers.

    Identical requests that arrive while the first is still querying wait
    for its result instead of issuing their own (also when ttl is 0). If
    the database fails, a value cached within STALE_SECONDS is returned
    instead, with X-Data-Stale headers on `response`.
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
    try:
        if not leader:
            return pending.result()  # re-raises the leader's error
        try:
            value = compute()
        except BaseException as exc:  # errors propagate and are never cached
            with _lock:
                _pending.pop(key, None)
            pending.set_exception(exc)
            raise
    except DEPENDENCY_ERRORS:
        stale = _serve_stale(key, now, response) if ttl > 0 else None
        if stale is None:
            raise
        return stale[1]  # type: ignore[return-value]
    with _lock:
        _pending.pop(key, None)
        if ttl > 0:
            if len(_entries) >= MAX_ENTRIES:
                expired = [k for k, (expires, _) in _entries.items() if now - expires > STALE_SECONDS]
                for old_key in expired or [next(iter(_entries))]:
                    _entries.pop(old_key, None)
            _entries[key] = (now + ttl, value)
    pending.set_result(value)
    return value


def forget(key: Hashable) -> None:
    with _lock:
        _entries.pop(key, None)


def clear() -> None:
    with _lock:
        _entries.clear()
