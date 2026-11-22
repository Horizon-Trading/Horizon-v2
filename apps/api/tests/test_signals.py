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
        select = self.db.table.return_value.select.call_args.args[0]
        self.assertTrue(select.startswith("*,"))
        self.assertIn("feature_data", select)
        self.assertNotIn("raw_data", select)

    def test_history_checks_existence_without_joined_detail(self):
        exists = self.db.table.return_value.select.return_value.eq.return_value.limit.return_value
        exists.execute.return_value.data = [{"id": "s"}]
        rows = self.db.table.return_value.select.return_value.eq.return_value.order.return_value.order.return_value
        rows.limit.return_value.execute.return_value.data = [
            {"id": 1, "signal_id": "s", "recorded_at": "2026-11-05T00:00:00Z", "model_version": "normal-log-returns-v1",
             "score": 61.5, "confidence": .3, "expected_return": .01, "probability_profit": .6, "updated_at": None}]
        response = self.client.get("/signals/11111111-1111-1111-1111-111111111111/history")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["data"]["score"], 61.5)
        selects = [call.args[0] for call in self.db.table.return_value.select.call_args_list]
        self.assertEqual(selects[0], "id")
        self.assertNotIn("analysis", selects[1])
        self.assertIn("score:data->score", selects[1])
        exists.execute.return_value.data = []
        self.assertEqual(self.client.get("/signals/11111111-1111-1111-1111-111111111111/history").status_code, 404)

    def test_invalid_and_missing_signal(self):
        self.assertEqual(self.client.get("/signals/bad-id").status_code, 422)
        self.db.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = []
        self.assertEqual(self.client.get("/signals/11111111-1111-1111-1111-111111111111").status_code, 404)

    def test_joined_signal_and_feed_bounds(self):
        query = self.db.table.return_value.select.return_value.order.return_value.order.return_value
        query.range.return_value.execute.return_value.data = [{"id": "signal", "news_event": {"raw_data": {"body": "large"}}}]
        response = self.client.get("/signals?limit=2&offset=4")
        self.assertEqual(response.status_code, 200)
        query.range.assert_called_once_with(4, 5)
        self.assertNotIn("raw_data", response.json()[0]["news_event"])
        self.assertEqual(self.client.get("/signals?limit=101").status_code, 422)
        select = self.db.table.return_value.select.call_args.args[0]
        self.assertNotIn("analysis", select)
        self.assertNotIn("feature_data", select)
        self.assertNotIn("summary", select)
        self.assertNotIn("news_events(*)", select)
        self.assertNotIn("(*)", select)
        self.assertNotIn("raw_data", select)
