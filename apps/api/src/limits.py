"""A small limit per visitor, kept in memory only. The database adds an overall limit
that also holds with several API instances."""
from collections import deque
from hashlib import sha256
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request

MAX_KEYS = 10_000
_seen: dict[str, deque] = {}
_lock = Lock()


def limit_visitor(request: Request, action: str, allowed: int, seconds: float = 3600) -> None:
    """Raises 429 after `allowed` uses. The web server passes the visitor's address;
    without one only the overall limit applies."""
    address = request.headers.get("x-horizon-client")
    if not address:
        return
    key, now = sha256(f"{action}:{address}".encode()).hexdigest(), monotonic()
    with _lock:
        if len(_seen) >= MAX_KEYS:
            _seen.pop(next(iter(_seen)))
        times = _seen.setdefault(key, deque())
        while times and times[0] <= now - seconds:
            times.popleft()
        if len(times) >= allowed:
            raise HTTPException(status_code=429, detail="Too many requests. Try again later.")
        times.append(now)
