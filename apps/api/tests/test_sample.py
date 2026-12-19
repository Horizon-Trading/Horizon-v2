import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from src.routes.sample import SAMPLE

TRADED, SKIPPED = (signal["id"] for signal in SAMPLE["signals"])


class SampleTests(unittest.TestCase):
    def setUp(self):
        config, self.db = ModuleType("src.config"), ModuleType("src.db")
        config.settings = SimpleNamespace(cors_origins=[], horizon_api_token="", api_cache_seconds=0)
        self.db.supabase = MagicMock()
        with patch.dict(sys.modules, {"src.config": config, "src.db": self.db}):
            from src import main
        for name, value in (("settings", config.settings), ("supabase", self.db.supabase)):
            patcher = patch.object(main, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = TestClient(main.app)

    def test_records_match_the_database_fixture(self):
        path = Path(__file__).resolve().parents[3] / "supabase" / "fixtures" / "sample.sql"
        embedded = path.read_text(encoding="utf-8").split("$sample$")[1]
        self.assertEqual(json.loads(embedded), SAMPLE)

    def test_every_record_is_synthetic(self):
        self.assertEqual(SAMPLE["article"]["provider"], "sample")
        for signal in SAMPLE["signals"]:
            self.assertEqual(signal["news_event"]["provider"], "sample")
            self.assertEqual(signal["market_snapshot"]["feature_data"]["feed"], "synthetic")

    def test_list_and_detail_show_public_fields_without_the_database(self):
        body = self.client.get("/sample").json()
        self.assertEqual([signal["ticker"] for signal in body["signals"]], ["XMPLA", "XMPLB"])
        self.assertEqual(body["trades"][0]["realized_pnl"], 20)
        self.assertNotIn("client_order_id", json.dumps(body))
        detail = self.client.get(f"/sample/signals/{TRADED}").json()
        self.assertEqual(detail["signal"]["analysis"]["direction"], "long")
        self.assertEqual(len(detail["trades"]), 1)
        self.assertNotIn("daily_log_returns", json.dumps(detail))
        self.assertEqual(self.client.get(f"/sample/signals/{SKIPPED}").json()["trades"], [])
        self.db.supabase.table.assert_not_called()
        self.db.supabase.rpc.assert_not_called()

    def test_unknown_signals_and_writes_are_refused(self):
        self.assertEqual(self.client.get("/sample/signals/99999999-9999-9999-9999-999999999999").status_code, 404)
        self.assertEqual(self.client.get("/sample/signals/../portfolio").status_code, 404)
        for method in ("post", "put", "patch", "delete"):
            for path in ("/sample", f"/sample/signals/{TRADED}"):
                self.assertEqual(getattr(self.client, method)(path).status_code, 405)


if __name__ == "__main__":
    unittest.main()
