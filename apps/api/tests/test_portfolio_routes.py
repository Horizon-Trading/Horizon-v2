import os
os.environ.setdefault("API_CACHE_SECONDS", "0")  # route tests reuse paths with new mock data
import importlib
import sys
import unittest
from types import ModuleType
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient


class Table:
    """Minimal PostgREST query recorder returning canned rows per table."""

    def __init__(self, rows):
        self.rows, self.calls = rows, []

    def __getattr__(self, name):
        def method(*args, **kwargs):
            self.calls.append((name, args))
            return self
        return method

    def execute(self):
        return MagicMock(data=self.rows)


class PortfolioRouteTests(unittest.TestCase):
    def setUp(self):
        self.tables = {
            "portfolio_snapshots": Table([{"id": "s", "captured_at": "2026-11-05T21:00:00+00:00", "equity": 1000,
                                           "cash": 900, "buying_power": 1800, "trading_enabled": False,
                                           "broker_positions": [], "history_error": None, "holdings": 99, "stale_marks": 1,
                                           "missing_marks": 0}]),
            "portfolio_history": Table([{"refreshed_at": "2026-11-05T21:00:00+00:00", "observed_at": "2026-11-04T05:00:00+00:00",
                                         "equity": 100, "profit_loss_pct": 0, "base_value": 100},
                                        {"refreshed_at": "2026-11-05T21:00:00+00:00", "observed_at": "2026-11-05T05:00:00+00:00",
                                         "equity": 105, "profit_loss_pct": .05, "base_value": 100}]),
            "positions": Table([]),
        }
        db = ModuleType("src.db")
        db.supabase = MagicMock()
        db.supabase.table.side_effect = lambda name: self.tables[name]
        db.supabase.rpc.return_value.execute.return_value.data = {
            "closed_trades": 2, "winning_trades": 1, "realized_pnl": 5, "closed_gross_pnl": 4, "closed_net_pnl": 2,
            "net_gains": 6, "net_losses": 4, "trades_without_fees": 0}
        with patch.dict(sys.modules, {"src.db": db}):
            sys.modules.pop("src.routes.portfolio", None)
            routes = importlib.import_module("src.routes.portfolio")
        patcher = patch.object(routes, "supabase", db.supabase)
        patcher.start()
        self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(routes.router)
        self.client = TestClient(app)

    def test_portfolio_uses_normalized_history_without_snapshot_json(self):
        body = self.client.get("/portfolio").json()
        self.assertEqual(body["performance"]["total_return"], .05)
        self.assertEqual(len(body["performance"]["equity_curve"]), 2)
        self.assertEqual((body["trades"]["win_rate"], body["trades"]["profit_factor"], body["trades"]["net_pnl"]), (.5, 1.5, 2))
        self.assertEqual(body["open_realized_pnl"], 1)
        self.assertEqual((body["account_check"]["equity"], body["account_check"]["difference"]), (999, -1))
        self.assertNotIn("history", body["snapshot"])
        select = next(args for name, args in self.tables["portfolio_snapshots"].calls if name == "select")
        self.assertNotIn("*", select[0])
        self.assertNotIn("history,", select[0] + ",")

    def test_missing_history_leaves_performance_unavailable(self):
        self.tables["portfolio_history"].rows = []
        body = self.client.get("/portfolio").json()
        self.assertIsNone(body["performance"]["total_return"])
        self.assertEqual(body["performance"]["equity_curve"], [])


if __name__ == "__main__":
    unittest.main()
