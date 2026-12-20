"""Disconnects, restarts and failed writes against an in-memory store."""
import importlib
import sys
import unittest
from datetime import datetime, timedelta, timezone
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

START = datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc)


class Query:
    """Just enough of PostgREST for feed_checkpoints and feed_gaps."""

    def __init__(self, rows):
        self.rows, self.action, self.filters, self.count = rows, None, [], None

    def select(self, _columns):
        return self

    def insert(self, rows):
        self.action = lambda: [self.rows.append({"id": len(self.rows) + 1, "attempts": 0, "articles_checked": 0,
                                                 "resume_from": None, **row}) for row in rows]
        return self

    def upsert(self, row):
        def write():
            self.rows[:] = [old for old in self.rows if old["feed"] != row["feed"]] + [row]
        self.action = write
        return self

    def update(self, changes):
        self.action = lambda: [row.update(changes) for row in self.matches()]
        return self

    def eq(self, name, value):
        self.filters.append(lambda row: row[name] == value)
        return self

    def lte(self, name, value):
        self.filters.append(lambda row: row[name] <= value)
        return self

    def order(self, _name):
        return self

    def limit(self, count):
        self.count = count
        return self

    def matches(self):
        return [row for row in self.rows if all(test(row) for test in self.filters)]

    def execute(self):
        if self.action:
            self.action()
            return SimpleNamespace(data=[])
        return SimpleNamespace(data=[dict(row) for row in self.matches()[:self.count]])


class GapTests(unittest.TestCase):
    def setUp(self):
        config, repository, process = ModuleType("config"), ModuleType("news.repository"), ModuleType("news.process")
        self.settings = config.settings = SimpleNamespace(
            recovery_interval_seconds=300, heartbeat_interval_seconds=300, news_gap_overlap_seconds=120,
            news_gap_max_hours=24, news_gap_recovery_enabled=True, alpaca_news_history_url="https://news.invalid",
            alpaca_api_key_id="k", alpaca_api_secret_key="s")
        self.tables = {"feed_checkpoints": [], "feed_gaps": []}
        repository.supabase = MagicMock()
        repository.supabase.table.side_effect = lambda name: Query(self.tables[name])
        self.stored: dict[int, bool] = {}  # article id -> recovered label of its first delivery
        self.failing: set[int] = set()
        process.process_news = self.store
        modules = patch.dict(sys.modules, {"config": config, "news.repository": repository, "news.process": process})
        modules.start()
        self.addCleanup(modules.stop)
        sys.modules.pop("news.gaps", None)
        self.gaps = importlib.import_module("news.gaps")
        self.addCleanup(sys.modules.pop, "news.gaps", None)
        self.published: list[dict] = []
        self.fetches = 0
        history = patch.object(self.gaps, "fetch_history", self.history)
        history.start()
        self.addCleanup(history.stop)
        status = patch.object(self.gaps, "record_status")
        self.record_status = status.start()
        self.addCleanup(status.stop)
        clock = patch.object(self.gaps, "utc_now", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.now = START
        self.feed = self.gaps.FeedProgress()

    def store(self, article, recovered=False):
        if article["id"] in self.failing:
            return False
        self.stored.setdefault(article["id"], recovered)
        return True

    def history(self, start, end, token):
        self.fetches += 1
        found = [a for a in self.published if start <= self.gaps.parse(a["updated_at"]) <= end]
        first = int(token or 0)
        more = first + 50 < len(found)
        return {"news": found[first:first + 50], "token": str(first + 50) if more else None}

    def publish(self, number, seconds, live=True):
        self.now = START + timedelta(seconds=seconds)
        article = {"id": number, "updated_at": self.now.isoformat()}
        self.published.append(article)
        if live:
            self.feed.processing(article)
            self.feed.processed(article, self.store(article))

    def tick(self, seconds):
        self.now = START + timedelta(seconds=seconds)
        self.feed.tick()

    def gap(self, index=-1):
        return self.tables["feed_gaps"][index]

    def test_first_start_has_nothing_to_recover(self):
        self.feed.connected()
        self.tick(0)
        self.assertEqual(self.tables["feed_gaps"], [])
        self.assertEqual(self.tables["feed_checkpoints"][0]["complete_through"], START.isoformat())

    def test_disconnect_and_restart_recover_each_article_once(self):
        self.feed.connected()
        self.tick(0)
        self.publish(1, 100)
        self.publish(2, 390)
        self.tick(400)
        self.feed.disconnected()
        self.publish(3, 500, live=False)
        self.publish(4, 900, live=False)
        self.feed = self.gaps.FeedProgress()  # the process restarts and forgets everything
        self.now = START + timedelta(seconds=1000)
        self.feed.connected()
        self.tick(1000)
        self.assertEqual(self.stored, {1: False, 2: False, 3: True, 4: True})
        self.assertEqual((self.gap()["status"], self.gap()["started_at"], self.gap()["ended_at"]),
                         ("recovered", (START + timedelta(seconds=400)).isoformat(),
                          (START + timedelta(seconds=1000)).isoformat()))
        # Quiet ticks afterwards add no gaps and rarely write.
        for seconds in (1060, 1120, 1180):
            self.tick(seconds)
        self.assertEqual(len(self.tables["feed_gaps"]), 1)
        self.assertEqual(self.fetches, 1)

    def test_gap_is_saved_before_backfill_and_stays_visible_when_it_fails(self):
        self.feed.connected()
        self.tick(0)
        self.feed.disconnected()
        self.now += timedelta(seconds=600)
        self.feed.connected()
        with patch.object(self.gaps, "fetch_history", side_effect=TimeoutError()):
            for attempt in range(self.gaps.MAX_ATTEMPTS):
                self.tick(600 + attempt * 2000)
                self.assertEqual(self.gap()["attempts"], attempt + 1)
        self.assertEqual((self.gap()["status"], self.gap()["error"]), ("unresolved", "TimeoutError"))

    def test_time_beyond_the_limit_is_recorded_as_unresolved(self):
        self.feed.connected()
        self.tick(0)
        self.feed.disconnected()
        self.now = START + timedelta(hours=30)
        self.feed.connected()
        self.tick(30 * 3600)
        old, recent = self.tables["feed_gaps"]
        self.assertEqual((old["status"], old["error"]), ("unresolved", "older_than_limit"))
        self.assertEqual(old["ended_at"], recent["started_at"])
        self.assertEqual(recent["status"], "recovered")

    def test_failed_write_is_recovered_without_a_disconnect(self):
        self.feed.connected()
        self.tick(0)
        self.failing = {1}
        self.publish(1, 200)
        self.publish(2, 210)
        self.tick(220)
        self.assertEqual(self.gap()["status"], "open")
        self.failing = set()
        self.tick(400)
        self.assertEqual(self.gap()["status"], "recovered")
        self.assertEqual(self.stored, {1: True, 2: False})

    def test_heartbeat_stops_with_the_connection(self):
        self.feed.connected()
        self.tick(0)
        self.record_status.assert_called_once_with("news_stream", "connected")
        self.feed.disconnected()
        self.tick(60)
        self.record_status.assert_called_once()

    def test_unfinished_article_holds_the_checkpoint(self):
        self.feed.connected()
        self.tick(0)
        # Received late after waiting in the queue, and still running when the process dies.
        self.now = START + timedelta(seconds=390)
        self.feed.processing({"id": 1, "updated_at": (START + timedelta(seconds=50)).isoformat()})
        self.tick(400)
        self.assertEqual(self.feed._complete_through, START + timedelta(seconds=50))

    def test_large_gap_continues_across_runs(self):
        self.feed.connected()
        self.tick(0)
        self.feed.disconnected()
        for number in range(120):
            self.publish(number, 100 + number, live=False)
        self.now = START + timedelta(seconds=1000)
        self.feed.connected()
        with patch.object(self.gaps, "MAX_PAGES_PER_RUN", 1):
            self.tick(1000)
            self.assertEqual((self.gap()["status"], self.gap()["attempts"]), ("open", 0))
            # The overlap is re-read each time; progress must still be made.
            self.settings.news_gap_overlap_seconds = 0
            for run in range(3):
                self.tick(1010 + run)
        self.assertEqual(self.gap()["status"], "recovered")
        self.assertEqual(len(self.stored), 120)

    def test_disabled_recovery_still_records_the_gap(self):
        self.settings.news_gap_recovery_enabled = False
        self.feed.connected()
        self.tick(0)
        self.feed.disconnected()
        self.now += timedelta(seconds=600)
        self.feed.connected()
        self.tick(600)
        self.assertEqual((self.gap()["status"], self.gap()["error"]), ("unresolved", "recovery_disabled"))
        self.assertEqual(self.fetches, 0)


if __name__ == "__main__":
    unittest.main()
