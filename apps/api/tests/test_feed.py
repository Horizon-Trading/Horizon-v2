import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from src import cache
from src.feed import feed_status

START = datetime(2026, 12, 1, 15, tzinfo=timezone.utc)


class FeedStateTests(unittest.TestCase):
    def setUp(self):
        self.workers = [{"component": "news_stream", "status": "connected", "updated_at": START.isoformat(),
                         "recent_errors": 0, "errors_since": None}]
        self.ingested = START.isoformat()

    def state(self, minutes, due=None, gaps=0):
        now = START + timedelta(minutes=minutes)
        return feed_status(now, self.workers, self.ingested, due, gaps, 300)["state"]

    def beat(self, minutes, status="connected"):
        self.workers[0].update(status=status, updated_at=(START + timedelta(minutes=minutes)).isoformat())

    def test_worker_failure_and_restart(self):
        self.assertEqual(self.state(1), "live")
        self.assertEqual(self.state(7), "live")
        self.assertEqual(self.state(9), "stopped")
        self.beat(10, "reconnecting")
        self.assertEqual(self.state(10), "reconnecting")
        self.beat(11)
        self.assertEqual(self.state(11), "live")

    def test_quiet_market_is_not_a_stopped_worker(self):
        self.beat(120)
        self.assertEqual(self.state(121), "quiet")
        self.assertEqual(self.state(130), "stopped")
        self.ingested = None
        self.assertEqual(self.state(121), "quiet")

    def test_overdue_work_and_open_gaps_are_delayed(self):
        self.assertEqual(self.state(1, due=(START - timedelta(minutes=5)).isoformat()), "live")
        self.assertEqual(self.state(1, due=(START - timedelta(minutes=20)).isoformat()), "delayed")
        self.assertEqual(self.state(1, gaps=1), "delayed")

    def test_missing_heartbeat_is_unknown(self):
        self.workers = []
        self.assertEqual(self.state(1), "unknown")

    def test_old_errors_are_not_counted(self):
        self.workers[0].update(recent_errors=3, errors_since=(START - timedelta(hours=2)).isoformat())
        self.assertEqual(feed_status(START, self.workers, None, None, 0, 300)["recent_errors"], 3)
        self.assertEqual(feed_status(START + timedelta(days=1), self.workers, None, None, 0, 300)["recent_errors"], 0)


class FeedRouteTests(unittest.TestCase):
    def test_public_status_exposes_no_internals(self):
        config, db = ModuleType("src.config"), ModuleType("src.db")
        config.settings = SimpleNamespace(cors_origins=[], horizon_api_token="", app_env="development", dashboard_password="", api_cache_seconds=0,
                                          heartbeat_interval_seconds=300)
        db.supabase = MagicMock()
        with patch.dict(sys.modules, {"src.config": config, "src.db": db}):
            from src import main
        now = datetime.now(timezone.utc).isoformat()
        tables = {"worker_status": [{"component": "news_stream", "status": "reconnecting", "updated_at": now,
                                     "error": "SECRET", "recent_errors": 2, "errors_since": now}],
                  "feed_gaps": [{"id": 1, "status": "open", "error": "SECRET"}], "news_articles": [{"received_at": now}]}

        def table(name):
            query = MagicMock()
            for method in ("select", "eq", "order", "limit"):
                getattr(query, method).return_value = query
            query.execute.return_value.data = tables[name]
            return query

        db.supabase.table.side_effect = table
        db.supabase.rpc.return_value.execute.return_value.data = {"snapshots": 7, "oldest_pending_snapshot": None}
        cache.clear()
        self.addCleanup(cache.clear)
        with patch.object(main, "settings", config.settings), patch.object(main, "supabase", db.supabase):
            client = TestClient(main.app)
            public, owner = client.get("/feed-status").json(), client.get("/status").json()
        self.assertEqual(set(public), {"state", "checked_at", "last_ingested_at"})
        self.assertEqual(public["state"], "reconnecting")
        self.assertNotIn("SECRET", json.dumps(public))
        self.assertEqual((owner["feed"]["recent_errors"], owner["feed"]["open_gaps"]), (2, 1))
        self.assertEqual(db.supabase.rpc.call_count, 1, "both routes share one read")


if __name__ == "__main__":
    unittest.main()
