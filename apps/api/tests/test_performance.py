import os
os.environ.setdefault("API_CACHE_SECONDS", "0")
import importlib
import sys
import unittest
from types import ModuleType
from unittest.mock import MagicMock, patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src import cache


def day(date, cash, holdings=0, **changes):
    return {"trading_day": date, "captured_at": date + "T21:00:00+00:00", "cash": cash, "holdings": holdings, "equity": cash + holdings,
            "stale_marks": 0, "missing_marks": 0, **changes}


SUMMARY = {
    "days": [day("2026-12-03", 1000), day("2026-12-04", 700, 500, stale_marks=1), day("2026-12-05", 700, 500), day("2026-12-07", 900)],
    "flows": [], "fees": [], "versions": ["v1", "v2"],
    "trades": {"closed_trades": 3, "winning_trades": 1, "closed_gross_pnl": 16, "closed_net_pnl": 10, "net_gains": 20, "net_losses": 10,
               "trades_without_fees": 0},
    "signals": [{"status": "measured", "direction": "long", "traded": False, "signals": 4, "gains": 3, "return_sum": .08},
                {"status": "pending", "direction": "long", "traded": True, "signals": 2, "gains": 0, "return_sum": None}]}


class PerformanceRouteTests(unittest.TestCase):
    def setUp(self):
        cache.clear()
        db = ModuleType("src.db")
        self.db = db.supabase = MagicMock()
        self.db.rpc.return_value.execute.return_value.data = SUMMARY
        self.prices = self.db.table.return_value.select.return_value.eq.return_value.gte.return_value.lte.return_value.order.return_value.limit.return_value.execute
        self.prices.return_value.data = [{"session_date": "2026-12-03", "close": 500}, {"session_date": "2026-12-07", "close": 505}]
        with patch.dict(sys.modules, {"src.db": db}):
            sys.modules.pop("src.routes.performance", None)
            routes = importlib.import_module("src.routes.performance")
        patcher = patch.object(routes, "supabase", self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(routes.router)
        self.client = TestClient(app)

    def test_summary_separates_account_trades_and_signals(self):
        body = self.client.get("/performance?from=2026-12-01&to=2026-12-07&version=v1").json()
        self.assertEqual(body["filters"], {"from": "2026-12-01", "to": "2026-12-07", "version": "v1"})
        account = body["account"]
        self.assertEqual((account["start_date"], account["days"], account["days_with_old_prices"]), ("2026-12-03", 4, 1))
        self.assertAlmostEqual(account["total_return"], -.1)
        self.assertEqual((account["trading_pnl"], account["max_drawdown"]), (-100, .25))
        self.assertEqual((body["trades"]["closed_trades"], body["trades"]["profit_factor"]), (3, 2))
        self.assertEqual((body["signals"]["total"], body["signals"]["pending"], body["signals"]["long"]["gain_rate"]), (6, 2, .75))
        self.assertEqual((body["benchmark"]["status"], body["benchmark"]["missing_dates"]), ("partial", ["2026-12-04"]))

    def test_benchmark_failure_leaves_the_account_visible(self):
        self.prices.side_effect = httpx.ConnectError("down")
        with self.assertLogs("src.routes.performance", "WARNING"):
            response = self.client.get("/performance")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual((body["benchmark"]["status"], body["benchmark"]["load_failed"], body["benchmark"]["series"]), ("unavailable", True, []))
        self.assertEqual(len(body["account"]["series"]), 4)

    def test_invalid_ranges_fail_before_reading_data(self):
        for query in ("from=2026-12-02&to=2026-12-01", "from=2025-01-01&to=2026-12-01", "from=yesterday", "version=a%20b"):
            for path in ("/performance", "/performance/trades", "/performance/signals"):
                self.assertEqual(self.client.get(f"{path}?{query}").status_code, 422, query)
        self.db.rpc.assert_not_called()
        self.assertEqual(self.client.get("/performance?from=2025-12-02&to=2026-12-02").status_code, 200)
        self.assertEqual(self.client.get("/performance?to=0001-01-01").status_code, 422)

    def test_details_use_the_same_filters_and_no_private_fields(self):
        self.db.rpc.return_value.execute.return_value.data = [{"ticker": "AAA", "net_pnl": 5, "broker_order_id": "secret"}]
        query = "?from=2026-12-01&to=2026-12-07&version=v1&limit=10&offset=20"
        self.assertEqual(self.client.get("/performance/trades" + query).json(), [{"ticker": "AAA", "net_pnl": 5}])
        self.assertEqual(self.db.rpc.call_args.args, ("performance_trades", {
            "from_day": "2026-12-01", "to_day": "2026-12-07", "version": "v1", "row_limit": 10, "row_offset": 20}))
        self.client.get("/performance/signals" + query)
        self.assertEqual(self.db.rpc.call_args.args[0], "performance_signals")

    def test_empty_period_has_no_results(self):
        self.db.rpc.return_value.execute.return_value.data = {**SUMMARY, "days": [], "signals": [], "versions": [], "trades": {
            key: 0 for key in SUMMARY["trades"]}}
        body = self.client.get("/performance").json()
        for value in (body["account"]["total_return"], body["account"]["max_drawdown"], body["account"]["start_date"],
                      body["trades"]["win_rate"], body["trades"]["net_pnl"], body["signals"]["long"]["average_return"]):
            self.assertIsNone(value)


if __name__ == "__main__":
    unittest.main()
