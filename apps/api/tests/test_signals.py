import os
os.environ.setdefault("API_CACHE_SECONDS", "0")  # route tests reuse paths with new mock data
import importlib
import sys
import unittest
from types import ModuleType
from unittest.mock import MagicMock, patch
from fastapi import FastAPI
from fastapi.testclient import TestClient


class SignalApiTests(unittest.TestCase):
    def setUp(self):
        db = ModuleType("src.db")
        db.supabase = MagicMock()
        with patch.dict(sys.modules, {"src.db": db}):
            self.routes = importlib.import_module("src.routes.signals")
        self.mock = patch.object(self.routes, "supabase", db.supabase)
        self.mock.start()
        self.addCleanup(self.mock.stop)
        self.db = db.supabase
        app = FastAPI()
        app.include_router(self.routes.router)
        self.client = TestClient(app)

    def test_detail_includes_analysis_and_features(self):
        detail = self.db.table.return_value.select.return_value.eq.return_value.limit.return_value
        detail.execute.return_value.data = [{"id": "s", "analysis": {}, "news_event": {"id": "n"}}]
        self.assertEqual(self.client.get("/signals/11111111-1111-1111-1111-111111111111").status_code, 200)
        select = self.db.table.return_value.select.call_args_list[0].args[0]
        self.assertNotIn("*", select)
        self.assertIn(",analysis,", select)
        self.assertIn("feature_data", select)
        self.assertNotIn("raw_data", select)

    def test_detail_lists_original_predictions_first(self):
        by_id = self.db.table.return_value.select.return_value.eq.return_value
        by_id.limit.return_value.execute.side_effect = [
            MagicMock(data=[{"id": "s", "score": 10, "strategy_version": "v2", "analysis": {"direction": "watch"}}]),
            MagicMock(data=[{"status": "measured", "return_fraction": .02, "outcome_price": 102, "attempts": 1}])]
        self.db.rpc.return_value.execute.return_value.data = {"signals": 2, "median": .01, "extra": 1}
        by_id.order.return_value.limit.return_value.execute.return_value.data = [
            {"strategy_version": "v1", "score": 70, "inputs": {"headline": "T"}}, {"strategy_version": "v2", "score": 10}]
        body = self.client.get("/signals/11111111-1111-1111-1111-111111111111").json()
        self.assertEqual([(p["strategy_version"], p["score"]) for p in body["predictions"]], [("v1", 70), ("v2", 10)])
        self.assertEqual(body["predictions"][0]["inputs"], {"headline": "T"})
        self.db.rpc.assert_called_once()
        self.assertEqual(self.db.rpc.call_args.args[0], "comparable_outcomes")
        self.assertEqual(body["comparable"], {"signals": 2, "median": .01})
        self.assertEqual((body["direction"], body["outcome"]), ("watch", {"status": "measured", "return_fraction": .02, "outcome_price": 102}))
        by_id.order.assert_called_once_with("id")

    def test_trade_shows_orders_or_the_skip_reason(self):
        url = "/signals/11111111-1111-1111-1111-111111111111/trade"
        by_signal = self.db.table.return_value.select.return_value.eq.return_value
        orders, skips = by_signal.order.return_value.limit.return_value, by_signal.limit.return_value
        orders.execute.return_value.data, skips.execute.return_value.data = [], []
        self.assertEqual(self.client.get(url).json(), {"state": "not_evaluated", "skip": None, "orders": []})
        skips.execute.return_value.data = [{"reason": "score_too_low", "decided_at": "2026-12-01T15:00:00Z"}]
        self.assertEqual(self.client.get(url).json()["skip"]["reason"], "score_too_low")
        orders.execute.return_value.data = [{"id": "o", "status": "canceled", "executions": [], "events": [
            {"status": "canceled", "occurred_at": "2026-12-01T15:00:02Z"},
            {"status": "partially_filled", "occurred_at": "2026-12-01T15:00:01Z"}]}]
        body = self.client.get(url).json()
        self.assertEqual((body["state"], body["skip"]), ("ordered", None))
        self.assertEqual([event["status"] for event in body["orders"][0]["events"]], ["partially_filled", "canceled"])

    def test_history_starts_with_current_revision(self):
        current = self.db.table.return_value.select.return_value.eq.return_value.limit.return_value
        current.execute.return_value.data = [{"id": "s", "created_at": "2026-11-05T00:00:00Z",
                                              "updated_at": "2026-11-06T00:00:00Z", "model_version": "v1", "score": 70,
                                              "confidence": .3, "expected_return": .01, "probability_profit": .6}]
        rows = self.db.table.return_value.select.return_value.eq.return_value.order.return_value.order.return_value
        rows.limit.return_value.execute.return_value.data = [
            # legacy copy of the current revision, then a superseded one
            {"id": 2, "signal_id": "s", "recorded_at": "2026-11-06T00:00:00Z", "model_version": "v1", "score": 70,
             "confidence": .3, "expected_return": .01, "probability_profit": .6, "updated_at": "2026-11-06T00:00:00Z"},
            {"id": 1, "signal_id": "s", "recorded_at": "2026-11-05T00:00:00Z", "model_version": "v1", "score": 61.5,
             "confidence": .3, "expected_return": .01, "probability_profit": .6, "updated_at": "2026-11-05T00:00:00Z"}]
        response = self.client.get("/signals/11111111-1111-1111-1111-111111111111/history")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([(r["id"], r["data"]["score"]) for r in response.json()], [(0, 70), (1, 61.5)])
        selects = [call.args[0] for call in self.db.table.return_value.select.call_args_list]
        self.assertNotIn("analysis", selects[0] + selects[1])
        self.assertIn("score:data->score", selects[1])
        current.execute.return_value.data = []
        self.assertEqual(self.client.get("/signals/11111111-1111-1111-1111-111111111111/history").status_code, 404)

    def test_invalid_and_missing_signal(self):
        self.assertEqual(self.client.get("/signals/bad-id").status_code, 422)
        self.db.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = []
        self.assertEqual(self.client.get("/signals/11111111-1111-1111-1111-111111111111").status_code, 404)

    def feed(self, query="", rows=()):
        self.db.rpc.return_value.execute.return_value.data = list(rows)
        return self.client.get("/signals" + query)

    def test_feed_hides_payloads_and_passes_every_filter(self):
        response = self.feed("?ticker=brk.b&from=2026-12-01&to=2026-12-02&direction=long&min_score=55.5&limit=2&offset=4",
                             [{"id": "signal", "direction": "long", "trade_state": "skipped",
                               "outcome": {"status": "pending", "return_fraction": None},
                               "news_event": {"raw_data": {"body": "large"}}}])
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("raw_data", response.json()[0]["news_event"])
        self.assertEqual(response.json()[0]["trade_state"], "skipped")
        self.assertEqual(self.db.rpc.call_args.args, ("signal_feed", {
            "row_limit": 2, "row_offset": 4, "after_time": None, "after_id": None, "ticker_filter": "BRK.B",
            "from_day": "2026-12-01", "to_day": "2026-12-02", "direction_filter": "long", "min_score": 55.5, "ticker_list": None}))

    def test_next_cursor_continues_after_the_last_row(self):
        row = {"id": "11111111-1111-1111-1111-111111111111", "created_at": "2026-12-01T10:00:00.123456+00:00"}
        cursor = self.feed("?limit=1", [row]).headers["X-Next-Cursor"]
        self.assertNotIn("X-Next-Cursor", self.feed(f"?limit=2&offset=9&cursor={cursor}", [row]).headers)
        sent = self.db.rpc.call_args.args[1]
        self.assertEqual((sent["after_time"], sent["after_id"], sent["row_offset"]), (row["created_at"], row["id"], 0))

    def test_invalid_filters_fail_before_reading_data(self):
        for query in ("limit=101", "limit=0", "offset=-1", "cursor=nonsense", "ticker=A%20B", "ticker=" + "A" * 16, "ticker=1;--",
                      "direction=short", "min_score=101", "min_score=nan", "from=yesterday", "from=2026-12-02&to=2026-12-01"):
            self.assertEqual(self.feed("?" + query).status_code, 422, query)
        self.db.rpc.assert_not_called()
