import os
os.environ.setdefault("API_CACHE_SECONDS", "0")  # route tests reuse paths with new mock data
import sys
import unittest
from types import ModuleType
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from src.domain import news_with_latency


class NewsTests(unittest.TestCase):
    def test_latency_preserves_clock_skew_and_hides_payload(self):
        row = {"published_at": "2026-11-04T15:00:00Z", "received_at": "2026-11-04T15:00:05Z", "raw_data": {"content": "body"}}
        result = news_with_latency(row)
        self.assertEqual(result["ingestion_latency_seconds"], 5)
        self.assertNotIn("raw_data", result)
        self.assertIn("raw_data", row)
        self.assertIsNone(news_with_latency({})["ingestion_latency_seconds"])
        row["received_at"] = "2026-11-04T14:59:59Z"
        self.assertEqual(news_with_latency(row)["ingestion_latency_seconds"], -1)

    def test_feed_bounds_and_pagination(self):
        db = ModuleType("src.db")
        db.supabase = MagicMock()
        query = db.supabase.table.return_value.select.return_value.order.return_value.order.return_value
        query.range.return_value.execute.return_value.data = [{"id": "test"}]
        with patch.dict(sys.modules, {"src.db": db}):
            from src.routes.news import router
            app = FastAPI()
            app.include_router(router)
            client = TestClient(app)
            response = client.get("/news?limit=10&offset=5")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()[0]["id"], "test")
            query.range.assert_called_once_with(5, 14)
            columns = db.supabase.table.return_value.select.call_args.args[0]
            self.assertNotIn("*", columns)
            self.assertNotIn("raw_data", columns)
            row = {"id": "11111111-1111-1111-1111-111111111111", "published_at": "2026-12-01T10:00:00+00:00", "title": "T", "raw_data": {},
                   "tickers": [{"ticker": "A", "signal_id": None}, {"ticker": "B", "signal_id": "s"}]}
            db.supabase.rpc.return_value.execute.return_value.data = [row]
            response = client.get("/news/articles?limit=1")
            self.assertEqual([item["ticker"] for item in response.json()[0]["tickers"]], ["A", "B"])
            self.assertNotIn("raw_data", response.json()[0])
            client.get("/news/articles?limit=5&cursor=" + response.headers["X-Next-Cursor"])
            self.assertEqual(db.supabase.rpc.call_args.args, ("news_feed", {
                "row_limit": 5, "after_time": row["published_at"], "after_id": row["id"]}))
            for path in ("/news/articles?limit=101", "/news/articles?cursor=bad", "/news?limit=101", "/news?limit=0", "/news?offset=-1"):
                self.assertEqual(client.get(path).status_code, 422)


class TimingTests(unittest.TestCase):
    def stages(self, received="2026-12-01T15:10:00Z", available="2026-12-01T15:10:02Z", created="2026-12-01T10:10:03-05:00"):
        from src.domain import signal_timing
        return {row["stage"]: row for row in signal_timing({
            "created_at": created, "market_snapshot": {"available_at": available},
            "news_event": {"published_at": "2026-12-01T15:00:00Z", "received_at": received}})}

    def test_delayed_event_shows_latency_in_utc(self):
        stages = self.stages()
        self.assertEqual([row["seconds_since_published"] for row in stages.values()], [0, 600, 602, 603])
        self.assertEqual(stages["signal_created"]["at"], "2026-12-01T15:10:03+00:00")
        self.assertFalse(any(row["out_of_order"] for row in stages.values()))

    def test_missing_times_are_unknown(self):
        stages = self.stages(available=None)
        self.assertIsNone(stages["snapshot_available"]["at"])
        self.assertIsNone(stages["snapshot_available"]["seconds_since_published"])
        self.assertFalse(stages["signal_created"]["out_of_order"])

    def test_out_of_order_times_are_flagged(self):
        self.assertTrue(self.stages(received="2026-12-01T14:59:57Z")["received"]["out_of_order"])
        # Compared with the latest known earlier stage, even across a gap.
        stages = self.stages(available=None, created="2026-12-01T15:05:00Z")
        self.assertTrue(stages["signal_created"]["out_of_order"])


class CursorTests(unittest.TestCase):
    def setUp(self):
        db = ModuleType("src.db")
        db.supabase = MagicMock()
        self.db = db.supabase
        with patch.dict(sys.modules, {"src.db": db}):
            sys.modules.pop("src.routes.news", None)
            from src.routes import news
        patcher = patch.object(news, "supabase", db.supabase)
        patcher.start()
        self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(news.router)
        self.client = TestClient(app)

    def test_cursor_round_trip_and_keyset_filter(self):
        from src.domain import decode_cursor, encode_cursor
        cursor = encode_cursor("2026-11-04T15:00:00+00:00", "11111111-1111-1111-1111-111111111111")
        self.assertEqual(decode_cursor(cursor), ("2026-11-04T15:00:00+00:00", "11111111-1111-1111-1111-111111111111"))
        select = self.db.table.return_value.select.return_value
        page = select.lte.return_value.or_.return_value.order.return_value.order.return_value.limit.return_value
        page.execute.return_value.data = [{"id": "22222222-2222-2222-2222-222222222222",
                                           "published_at": "2026-11-04T14:00:00+00:00"}]
        response = self.client.get("/news?limit=1&cursor=" + cursor)
        self.assertEqual(response.status_code, 200)
        select.lte.assert_called_once_with("published_at", "2026-11-04T15:00:00+00:00")
        select.lte.return_value.or_.assert_called_once_with(
            'published_at.lt."2026-11-04T15:00:00+00:00",id.gt.11111111-1111-1111-1111-111111111111')
        self.assertEqual(decode_cursor(response.headers["X-Next-Cursor"])[1], "22222222-2222-2222-2222-222222222222")

    def test_invalid_cursor_is_rejected(self):
        for cursor in ("not-a-cursor", "aGVsbG8", ""):
            with self.subTest(cursor=cursor):
                status = self.client.get("/news?cursor=" + cursor).status_code
                self.assertIn(status, (422,))
