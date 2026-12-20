"""Resume the news feed after a disconnect, restart or failed write.

The checkpoint is the time up to which every article is known to be stored. When
the feed reconnects, the time since the checkpoint is saved as a gap and filled
from the provider's news history. Repeated articles are harmless: storage is
idempotent, and the first delivery decides whether an event counts as recovered.
"""
from datetime import datetime, timedelta, timezone
import logging
import threading

import httpx

from config import settings
from core.runtime import record_status
from news.process import process_news
from news.repository import supabase

logger = logging.getLogger(__name__)
FEED = "alpaca_news"
MAX_ATTEMPTS = 5
MAX_GAPS_PER_RUN = 5
MAX_PAGES_PER_RUN = 10
PAGE_SIZE = 50  # provider maximum
GAP_COLUMNS = "id,started_at,ended_at,resume_from,articles_checked,attempts"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def provider_time(article: dict) -> datetime:
    """When the provider last touched the article, which is how its history is searched."""
    now = utc_now()
    for field in ("updated_at", "created_at"):
        try:
            return min(now, parse(article[field]))
        except (KeyError, ValueError, AttributeError, TypeError):
            continue
    return now


class FeedProgress:
    """In-memory view of the live feed; the database holds what must survive a restart."""

    def __init__(self):
        self._lock = threading.Lock()
        self._connected = False
        self._reconnected_at: datetime | None = None  # a gap still has to be saved
        self._processing_since: datetime | None = None
        self._failed_since: datetime | None = None
        self._complete_through: datetime | None = None
        self._saved: datetime | None = None
        self._next_scan: datetime | None = None

    def connected(self) -> None:
        with self._lock:
            self._connected, self._reconnected_at = True, utc_now()

    def disconnected(self) -> None:
        with self._lock:
            self._connected = False

    def processing(self, article: dict) -> None:
        # The provider's time, not ours: articles may wait in the socket's queue.
        with self._lock:
            self._processing_since = provider_time(article)

    def processed(self, article: dict, stored: bool) -> None:
        with self._lock:
            self._processing_since = None
            if not stored:
                since = provider_time(article)
                self._failed_since = min(since, self._failed_since or since)

    def tick(self) -> None:
        """Save new gaps, move the checkpoint, then fill gaps that are due."""
        now = utc_now()
        if self._connected:
            # Shows that a silent feed is quiet rather than stopped.
            record_status("news_stream", "connected")
        with self._lock:
            reconnected, failed = self._reconnected_at, self._failed_since
            connected, busy = self._connected, self._processing_since
        if self._saved is None:
            self._load_checkpoint()
        starts = [failed] if failed else []
        if reconnected and self._complete_through:
            starts.append(self._complete_through)
        if starts:
            save_gap(min(starts), now, now)
            self._next_scan = None
        with self._lock:
            # Cleared only once the gap is stored, and only if nothing newer happened.
            if self._reconnected_at == reconnected:
                self._reconnected_at = None
            if self._failed_since == failed:
                self._failed_since = None
            settled = self._reconnected_at is None and self._failed_since is None
        if connected and settled:
            self._save_checkpoint(min(now, busy or now), force=bool(starts))
        if self._next_scan is None or now >= self._next_scan:
            found = fill_gaps(now)
            self._next_scan = None if found else now + timedelta(seconds=settings.recovery_interval_seconds)

    def _load_checkpoint(self) -> None:
        rows = supabase.table("feed_checkpoints").select("complete_through").eq("feed", FEED).limit(1).execute().data
        if rows:
            self._saved = self._complete_through = parse(rows[0]["complete_through"])

    def _save_checkpoint(self, at: datetime, force: bool) -> None:
        self._complete_through = max(at, self._complete_through or at)
        due = self._saved is None or (at - self._saved).total_seconds() >= settings.heartbeat_interval_seconds
        if not (due or force):
            return
        supabase.table("feed_checkpoints").upsert({
            "feed": FEED, "complete_through": self._complete_through.isoformat(), "updated_at": utc_now().isoformat(),
        }).execute()
        self._saved = self._complete_through


progress = FeedProgress()


def save_gap(start: datetime, end: datetime, now: datetime) -> None:
    """Record missing time before trying to fill it, so a crash cannot hide it."""
    start = min(start, end)
    limit = max(start, now - timedelta(hours=settings.news_gap_max_hours))
    rows = []
    if start < limit:
        rows.append({"feed": FEED, "started_at": start.isoformat(), "ended_at": min(limit, end).isoformat(),
                     "status": "unresolved", "error": "older_than_limit", "next_attempt_at": now.isoformat()})
    if limit < end:
        rows.append({"feed": FEED, "started_at": limit.isoformat(), "ended_at": end.isoformat(),
                     "status": "open", "error": None, "next_attempt_at": now.isoformat()})
    if not settings.news_gap_recovery_enabled:
        for row in rows:
            row.update(status="unresolved", error="recovery_disabled")
    if rows:
        supabase.table("feed_gaps").insert(rows).execute()
        logger.warning("News feed gap seconds=%s", int((end - start).total_seconds()))


def fill_gaps(now: datetime) -> int:
    """Backfill due gaps; returns how many were due."""
    if not settings.news_gap_recovery_enabled:
        return 0
    gaps = (supabase.table("feed_gaps").select(GAP_COLUMNS).eq("feed", FEED).eq("status", "open")
            .lte("next_attempt_at", now.isoformat()).order("next_attempt_at").order("id")
            .limit(MAX_GAPS_PER_RUN).execute().data)
    for gap in gaps:
        fill_gap(gap, now)
    return len(gaps)


def fill_gap(gap: dict, now: datetime) -> None:
    attempts = gap["attempts"] + 1
    # Written first so a crash still uses up an attempt.
    update_gap(gap, attempts=attempts,
               next_attempt_at=(now + timedelta(seconds=60 * 2 ** (attempts - 1))).isoformat())
    overlap = timedelta(seconds=settings.news_gap_overlap_seconds)
    start = parse(gap["resume_from"] or gap["started_at"]) - overlap
    checked, reached, token, error = gap["articles_checked"], None, None, None
    try:
        for _ in range(MAX_PAGES_PER_RUN):
            page = fetch_history(start, parse(gap["ended_at"]), token)
            for article in page["news"]:
                checked += 1
                if not process_news(article, recovered=True):
                    raise RuntimeError("Recovered article was not stored")
                reached = article.get("updated_at") or reached
            token = page["token"]
            if not token:
                break
    except Exception as exc:
        error = type(exc).__name__
    if error is None and token is None:
        update_gap(gap, status="recovered", articles_checked=checked, error=None, resolved_at=utc_now().isoformat())
        logger.info("News feed gap recovered id=%s articles_checked=%s", gap["id"], checked)
        return
    changes: dict = {"articles_checked": checked, "error": error}
    # Continue from the last stored article. Real progress restores the attempts.
    if reached and parse(reached) > start + overlap:
        changes.update(resume_from=reached)
        if error is None:
            changes.update(attempts=0, next_attempt_at=now.isoformat())
    if attempts >= MAX_ATTEMPTS and "attempts" not in changes:
        changes.update(status="unresolved", error=error or "too_many_articles", resolved_at=utc_now().isoformat())
    update_gap(gap, **changes)
    logger.warning("News feed gap not finished id=%s attempts=%s error=%s", gap["id"], attempts, error)


def update_gap(gap: dict, **changes) -> None:
    supabase.table("feed_gaps").update(changes).eq("id", gap["id"]).execute()


def fetch_history(start: datetime, end: datetime, token: str | None) -> dict:
    """One page of provider news, oldest update first."""
    params = {"start": start.isoformat(), "end": end.isoformat(), "sort": "asc", "limit": PAGE_SIZE,
              "include_content": "true"}
    if token:
        params["page_token"] = token
    response = httpx.get(settings.alpaca_news_history_url, params=params, timeout=15.0, headers={
        "APCA-API-KEY-ID": settings.alpaca_api_key_id,
        "APCA-API-SECRET-KEY": settings.alpaca_api_secret_key,
    })
    response.raise_for_status()
    body = response.json()
    if not isinstance(body, dict) or not isinstance(body.get("news"), list):
        raise ValueError("Invalid news history")
    return {"news": [article for article in body["news"] if isinstance(article, dict)],
            "token": body.get("next_page_token") or None}
