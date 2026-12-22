"""Who a request belongs to.

The web server sends the visitor's session token in x-horizon-session; only it
can, because every request also needs the API token. A session belongs to a
Supabase account, or to the shared dashboard login, which has no account data.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from secrets import compare_digest, token_urlsafe

import httpx
from fastapi import HTTPException, Request

from .cache import cached, forget
from .config import settings
from .db import supabase
from .domain import SESSION_COLUMNS

SESSION_DAYS = 30
# Pages send several requests at once. Signing out forgets the entry; another API
# instance could accept the token for this long.
SESSION_CACHE_SECONDS = 5


@dataclass(frozen=True)
class Viewer:
    user_id: str | None = None
    email: str | None = None


class NoSession(Exception):
    """Raised inside the cache so that unknown tokens are never remembered."""


def viewer(request: Request) -> Viewer:
    """Anyone allowed to see the dashboard; 401 otherwise."""
    token = request.headers.get("x-horizon-session", "")
    if token:
        try:
            return find_session(token)
        except NoSession:
            pass
    if settings.app_env != "production" and not settings.dashboard_password:
        return Viewer()  # local development without access protection
    raise HTTPException(status_code=401, detail="Sign in to continue")


def account(request: Request) -> str:
    """The user id behind a request for account data. Never taken from input."""
    user_id = viewer(request).user_id
    if user_id is None:
        raise HTTPException(status_code=403, detail="Sign in with your own account")
    return user_id


def hash_token(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def find_session(token: str) -> Viewer:
    key = hash_token(token)

    def load():
        rows = (supabase.table("user_sessions").select(SESSION_COLUMNS).eq("token_hash", key)
                .gt("expires_at", datetime.now(timezone.utc).isoformat()).limit(1).execute().data)
        if not rows:
            raise NoSession
        return Viewer(rows[0]["user_id"], rows[0]["email"])
    return cached(("session", key), load, ttl=SESSION_CACHE_SECONDS)


def sign_in(name: str, password: str) -> tuple[str, datetime, Viewer]:
    """Start a session; 401 when the name or password is wrong."""
    if settings.dashboard_password and compare_digest(name.encode(), settings.dashboard_user.encode()):
        found = Viewer() if compare_digest(password.encode(), settings.dashboard_password.encode()) else None
    else:
        found = check_password(name, password)
    if found is None:
        raise HTTPException(status_code=401, detail="The name or password is wrong")
    now = datetime.now(timezone.utc)
    supabase.table("user_sessions").delete().lt("expires_at", now.isoformat()).execute()
    token, expires_at = token_urlsafe(32), now + timedelta(days=SESSION_DAYS)
    supabase.table("user_sessions").insert({"token_hash": hash_token(token), "user_id": found.user_id, "email": found.email,
                                            "expires_at": expires_at.isoformat()}).execute()
    return token, expires_at, found


def check_password(email: str, password: str) -> Viewer | None:
    """Ask Supabase Auth. A separate request, so the shared database client never
    takes on the visitor's identity."""
    base, headers = settings.supabase_url.rstrip("/") + "/auth/v1", {"apikey": settings.supabase_secret_key}
    with httpx.Client(timeout=settings.database_timeout_seconds, headers=headers) as client:
        response = client.post(base + "/token", params={"grant_type": "password"}, json={"email": email, "password": password})
        if response.status_code == 429:
            raise HTTPException(status_code=429, detail="Too many attempts. Wait a few minutes.")
        if response.status_code in (400, 401, 403, 422):
            return None
        response.raise_for_status()
        body = response.json()
        try:
            # Horizon keeps its own session, so end the one Supabase just opened.
            client.post(base + "/logout", params={"scope": "local"}, headers={"Authorization": "Bearer " + body["access_token"]})
        except httpx.HTTPError:
            pass  # it expires by itself
    return Viewer(body["user"]["id"], body["user"]["email"])


def sign_out(token: str) -> None:
    key = hash_token(token)
    supabase.table("user_sessions").delete().eq("token_hash", key).execute()
    forget(("session", key))
