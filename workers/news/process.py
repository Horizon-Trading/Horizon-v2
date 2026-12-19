import logging
import re
from datetime import datetime, timezone

from core import throughput
from .repository import (save_article, save_event, save_events, record_snapshot_attempt,
                         record_signal_failure, pending_snapshot_events)
from .analysis import classify_event, summarize
from market_data.market_data import get_market_snapshot
from market_data.repository import save_snapshot, get_snapshot
from signals.scoring import score_signal
from signals.repository import save_signal, pending_signal_events
from core.retry import retry_persistence

logger = logging.getLogger(__name__)


def process_news(article: dict, recovered: bool = False) -> bool:
    """Store and process one article; `recovered` marks backfilled deliveries.

    Returns False when it still has to be delivered again because a write failed.
    Malformed articles return True: another delivery would not help.
    """
    received_at = datetime.now(timezone.utc).isoformat()
    throughput.count("articles_received")
    try:
        events = normalize_article(article)
        record = article_record(article, events)
    except (ValueError, TypeError, KeyError):
        throughput.count("articles_malformed")
        logger.warning("Skipping malformed news article")
        return True
    if not events:
        return True
    # The database keeps the first value when an article is delivered again.
    for row in (record, *events):
        row["received_at"] = received_at
    try:
        saved_article = retry_persistence(lambda: save_article(record))
    except Exception as exc:
        logger.error("Article persistence failed provider_event_id=%s error=%s",
                     record["provider_article_id"], type(exc).__name__)
        return False

    for event in events:
        event["article_id"] = saved_article["id"]
        # Lets the database tell a revision from a late replay of older text.
        event["provider_updated_at"] = record["provider_updated_at"]
        event["recovered"] = recovered
    try:
        saved_events = retry_persistence(lambda: save_events(events))
    except Exception as exc:
        # Fall back to per-ticker writes so one rejected row cannot drop the rest.
        logger.warning("Batched event write failed provider_event_id=%s error=%s",
                       record["provider_article_id"], type(exc).__name__)
        saved_events = None
    saved_by_ticker = {row["ticker"]: row for row in saved_events or []}

    stored = True
    for event in events:
        saved_event = None
        try:
            saved_event = saved_by_ticker.get(event["ticker"])
            if saved_event is None:
                saved_event = retry_persistence(lambda: save_event(event))
            throughput.count("events_saved")
            process_saved_event(saved_event)
        except Exception as exc:
            throughput.count("event_failures")
            # Once stored, an event has its own retry queues.
            stored = stored and saved_event is not None
            # A provider/persistence failure must not discard other symbols.
            # Do not log response bodies, raw articles or credentials.
            logger.error(
                "News processing failed provider_event_id=%s ticker=%s error=%s",
                event["provider_event_id"],
                event["ticker"],
                type(exc).__name__,
            )
    return stored


def process_saved_event(event: dict) -> None:
    if event.get("awaiting_snapshot") is False and event.get("awaiting_signal") is False:
        # A replayed delivery of fully processed work: the snapshot is the
        # first observation and never changes, so the signal would be identical.
        return
    snapshot = capture_snapshot(event)
    if snapshot is not None:
        throughput.count("signals_written" if save_signal(score_signal(event, snapshot)) else "signals_unchanged")


def capture_snapshot(event: dict) -> dict | None:
    # awaiting_snapshot is kept exact by a database trigger: only look up an
    # existing snapshot when the event may already have one.
    if event.get("awaiting_snapshot") is not True:
        existing = get_snapshot(event["id"])
        if existing is not None:
            return existing
    attempts = event.get("snapshot_attempts", 0)
    if attempts >= 5:
        return None
    due_at = event.get("next_snapshot_attempt_at")
    if (
        attempts > 0
        and due_at
        and datetime.fromisoformat(due_at.replace("Z", "+00:00"))
        > datetime.now().astimezone()
    ):
        return None
    if attempts > 0:
        # Retries persist the attempt before HTTP so a crash still consumes
        # budget. A first attempt needs no extra write: new events are not due
        # for recovery until their initial grace period has passed.
        record_snapshot_attempt(event)
    try:
        snapshot = save_snapshot(event["id"], get_market_snapshot(event["ticker"]))
    except Exception as exc:
        throughput.count("snapshot_failures")
        record_snapshot_attempt(event, type(exc).__name__)
        raise
    throughput.count("snapshots_captured")
    return snapshot


def recover_snapshots(batch_size: int = 20) -> dict[str, int]:
    """Process due snapshot and signal work; returns how many events were due per queue."""
    # Bounded batches: a large backlog drains over successive cycles instead
    # of being loaded into memory at once.
    snapshot_events = pending_snapshot_events(batch_size)
    for event in snapshot_events:
        try:
            process_saved_event(event)
        except Exception as exc:
            logger.warning(
                "Snapshot retry failed event_id=%s error=%s",
                event["id"],
                type(exc).__name__,
            )
    signal_events = pending_signal_events(batch_size)
    for event in signal_events:
        try:
            process_saved_event(event)
        except Exception as exc:
            logger.warning(
                "Signal retry failed event_id=%s error=%s",
                event["id"],
                type(exc).__name__,
            )
            try:
                # Bounded budget: permanently failing work leaves the queue.
                record_signal_failure(event, type(exc).__name__)
            except Exception as bookkeeping:
                logger.warning("Signal retry bookkeeping failed event_id=%s error=%s",
                               event["id"], type(bookkeeping).__name__)
    return {"snapshots": len(snapshot_events), "signals": len(signal_events)}


def article_record(article: dict, events: list[dict] | None = None) -> dict:
    """Article-level row shared by every ticker event of one provider article."""
    symbols = article.get("symbols") if isinstance(article.get("symbols"), list) else []
    updated_at = article.get("updated_at")
    return {
        "provider": "alpaca",
        "provider_article_id": str(article["id"]),
        "title": article["headline"],
        "url": article["url"],
        "summary": events[0]["summary"] if events else summarize(article),
        "event_type": events[0]["event_type"] if events else classify_event(article["headline"]),
        "source": article.get("source"),
        "author": article.get("author"),
        "symbols": [s.strip().upper() for s in symbols if isinstance(s, str) and s.strip()][:100],
        "published_at": article["created_at"],
        "provider_updated_at": updated_at if isinstance(updated_at, str) and updated_at.strip() else None,
        "raw_data": article,
    }


def normalize_article(article: dict) -> list[dict]:
    if not isinstance(article, dict):
        raise ValueError("Article must be an object")
    for field in ("headline", "url", "created_at"):
        if not isinstance(article.get(field), str) or not article[field].strip():
            raise ValueError(f"Missing {field}")
    if isinstance(article.get("id"), bool) or not isinstance(
        article.get("id"), (str, int)
    ):
        raise ValueError("Missing provider ID")
    if not str(article["id"]).strip():
        raise ValueError("Empty provider ID")
    published_at = datetime.fromisoformat(article["created_at"].replace("Z", "+00:00"))
    if published_at.tzinfo is None:
        raise ValueError("Publication timestamp must include timezone")
    symbols = article.get("symbols", [])
    if not isinstance(symbols, list):
        raise ValueError("Symbols must be an array")
    events: list[dict] = []
    seen: set[str] = set()
    # Summary and category depend only on the article, never on the ticker:
    # compute them once and share them across every ticker event.
    summary = None
    event_type = None

    for ticker in symbols:
        if not isinstance(ticker, str):
            continue
        ticker = ticker.strip().upper()
        if not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,14}", ticker) or ticker in seen:
            continue
        seen.add(ticker)
        if summary is None:
            summary = summarize(article)
            event_type = classify_event(article["headline"])
        events.append(
            {
                "provider": "alpaca",
                "provider_event_id": str(article["id"]),
                "ticker": ticker,
                "title": article["headline"],
                "summary": summary,
                "event_type": event_type,
                "url": article["url"],
                "source": article.get("source"),
                "author": article.get("author"),
                "published_at": article["created_at"],
            }
        )

    return events
