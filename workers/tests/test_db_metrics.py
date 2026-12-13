import json
import logging
import time
import unittest
import unittest.mock

import httpx

from core import db_metrics
from core.runtime import JsonFormatter


class FakeClient:
    def __init__(self, handler):
        self.postgrest = type("P", (), {})()
        self.postgrest.session = httpx.Client(transport=httpx.MockTransport(handler),
                                              base_url="https://db.example/rest/v1")


class DatabaseMetricsTests(unittest.TestCase):
    def setUp(self):
        self.reset()
        self.addCleanup(self.reset)

    @staticmethod
    def reset():
        db_metrics.take_summary()
        db_metrics._failures.clear()
        db_metrics._degraded = False

    def test_requests_are_counted_per_operation(self):
        client = FakeClient(lambda request: httpx.Response(503 if "rpc" in request.url.path else 200, json=[]))
        db_metrics.install(client)
        db_metrics.install(client)  # idempotent
        session = client.postgrest.session
        session.get("/news_events", params={"select": "id"})
        session.get("/news_events")
        session.post("/rpc/pending_snapshot_events")
        summary = db_metrics.take_summary()
        self.assertEqual(summary["requests"], 3)
        self.assertEqual(summary["errors"], 1)
        self.assertEqual(summary["operations"]["news_events:GET"]["count"], 2)
        self.assertEqual(summary["operations"]["rpc.pending_snapshot_events:POST"]["errors"], 1)
        self.assertEqual(db_metrics.take_summary()["requests"], 0, "windows reset")

    def test_connection_failures_are_counted(self):
        def refuse(request):
            raise httpx.ConnectError("refused", request=request)
        client = FakeClient(refuse)
        db_metrics.install(client)
        with self.assertRaises(httpx.ConnectError):
            client.postgrest.session.get("/signals")
        summary = db_metrics.take_summary()
        self.assertEqual((summary["requests"], summary["errors"]), (1, 1))

    def test_repeated_server_failures_mark_the_database_degraded(self):
        client = FakeClient(lambda request: httpx.Response(503 if "signals" in request.url.path else 400))
        db_metrics.install(client)
        for _ in range(5):
            client.postgrest.session.get("/orders")  # client errors are not overload
        self.assertFalse(db_metrics.degraded())
        with self.assertLogs("core.db_metrics", level="WARNING"):
            for _ in range(3):
                client.postgrest.session.get("/signals")
            self.assertTrue(db_metrics.degraded())
        with unittest.mock.patch.object(db_metrics.time, "monotonic", return_value=time.monotonic() + 121):
            with self.assertLogs("core.db_metrics", level="INFO"):
                self.assertFalse(db_metrics.degraded(), "recovers once failures age out")

    def test_summary_is_logged_as_structured_json(self):
        db_metrics.record("signals:POST", 0.02, False)
        with self.assertLogs("core.db_metrics", level="INFO") as logs:
            db_metrics.log_summary()
        entry = json.loads(JsonFormatter().format(logs.records[0]))
        self.assertEqual(entry["metrics"]["operations"]["signals:POST"]["avg_ms"], 20.0)
        self.assertIn("requests=1", entry["message"])

    def test_plain_records_have_no_metrics_field(self):
        record = logging.LogRecord("x", logging.INFO, __file__, 1, "hello", None, None)
        self.assertNotIn("metrics", json.loads(JsonFormatter().format(record)))
