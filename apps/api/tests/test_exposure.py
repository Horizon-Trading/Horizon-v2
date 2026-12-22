import json
import sys
from time import monotonic
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

import httpx
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient

from src import cache
from src.exposure import OWNER, PERMITTED, PUBLIC, WEB, expose

# One signal as stored internally. Every SECRET value is not cleared for the public.
SIGNAL = {
    "id": "s", "ticker": "XMPLA", "score": 71, "news_event_id": "SECRET",
    "analysis": {"direction": "long", "model_error": "SECRET",
                 "model": {"p05": -0.02, "histogram_counts": [1, 2], "seed": "SECRET"}},
    "news_event": {"id": "n", "title": "Headline", "raw_data": {"content": "SECRET"}, "provider_event_id": "SECRET",
                   "snapshot_error": "SECRET", "source": {"unexpected": "SECRET"}},
    "market_snapshot": {"price": 100, "market_cap": "SECRET",
                        "feature_data": {"as_of": "2026-10-02", "daily_log_returns": ["SECRET"],
                                         "bars": [{"date": "2026-10-02", "close": 99, "volume": "SECRET"}]}},
}


class ExposureTests(unittest.TestCase):
    def setUp(self):
        cache._entries.clear()
        self.addCleanup(cache._entries.clear)

    def test_public_signal_keeps_approved_fields_only(self):
        result = expose("signal", [SIGNAL], PUBLIC)[0]
        self.assertNotIn("SECRET", json.dumps(result))
        self.assertEqual(result["score"], 71)
        self.assertEqual(result["news_event"]["title"], "Headline")
        self.assertEqual(result["analysis"]["model"], {"p05": -0.02, "histogram_counts": [1, 2]})
        self.assertEqual(result["market_snapshot"]["feature_data"]["bars"], [{"date": "2026-10-02", "close": 99}])
        # The internal record is untouched.
        self.assertEqual(SIGNAL["news_event"]["raw_data"], {"content": "SECRET"})

    def test_owner_never_receives_raw_provider_payload(self):
        result = expose("signal", SIGNAL, OWNER)
        self.assertNotIn("raw_data", result["news_event"])
        self.assertEqual(result["market_snapshot"]["market_cap"], "SECRET")

    def test_missing_relations_stay_null(self):
        self.assertEqual(expose("signal", {"id": "s", "news_event": None}, PUBLIC), {"id": "s", "news_event": None})

    def test_unknown_audience_channel_or_resource_is_refused(self):
        for args in (("signal", {}, "partner", WEB), ("signal", {}, PUBLIC, "email"), ("portfolio", {}, PUBLIC, WEB)):
            with self.assertRaises(KeyError):
                expose(*args)

    def test_public_policy_has_no_private_fields(self):
        def names(allowed):
            for name, nested in allowed.items():
                yield name
                if nested is not None:
                    self.assertIsInstance(nested, dict, name)  # no unfiltered objects
                    yield from names(nested)
        public = {name for resource in PERMITTED[PUBLIC, WEB].values() for name in names(resource)}
        self.assertFalse(public & {"raw_data", "provider_event_id", "article_id", "snapshot_error", "equity", "cash",
                                   "buying_power", "broker_positions", "broker_order_id", "client_order_id", "error",
                                   "market_cap", "float_shares"})

    def test_cached_stale_and_error_responses_hide_pending_fields(self):
        app = FastAPI()
        failing = False

        def load():
            if failing:
                raise httpx.ConnectError("SECRET")
            return [SIGNAL]

        @app.get("/sample")
        def route(response: Response):
            return expose("signal", cache.cached(("sample",), load, ttl=60, response=response), PUBLIC)

        config, db = ModuleType("src.config"), ModuleType("src.db")
        config.settings = SimpleNamespace(cors_origins=[], horizon_api_token="", app_env="development", dashboard_password="", api_cache_seconds=0)
        db.supabase = MagicMock()
        with patch.dict(sys.modules, {"src.config": config, "src.db": db}):
            from src.main import dependency_error
        app.add_exception_handler(httpx.HTTPError, dependency_error)
        client = TestClient(app)
        for _ in range(2):  # computed, then cached
            self.assertNotIn("SECRET", client.get("/sample").text)
        # Expire the entry, then fail: the API falls back to the stale copy.
        cache._entries[("sample",)] = (monotonic() - 1, [SIGNAL])
        failing = True
        stale = client.get("/sample")
        self.assertEqual(stale.headers["X-Data-Stale"], "true")
        self.assertIn("Headline", stale.text)
        self.assertNotIn("SECRET", stale.text)
        cache._entries.clear()
        with self.assertLogs("src.main", level="WARNING"):
            error = client.get("/sample")
        self.assertEqual(error.status_code, 503)
        self.assertNotIn("SECRET", error.text)


if __name__ == "__main__":
    unittest.main()
