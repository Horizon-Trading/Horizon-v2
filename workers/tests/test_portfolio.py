import importlib
import sys
import unittest
from datetime import datetime, timedelta, timezone
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

ACCOUNT = {"equity": "1000", "cash": "900", "buying_power": "1800"}


class PortfolioCaptureTests(unittest.TestCase):
    def setUp(self):
        config = ModuleType("config")
        config.settings = SimpleNamespace(paper_trading_enabled=False, portfolio_open_interval_seconds=300,
                                          portfolio_closed_interval_seconds=3600,
                                          alpaca_paper_url="https://paper-api.alpaca.markets/v2")
        self.settings = config.settings
        repository = ModuleType("news.repository")
        repository.supabase = MagicMock()
        self.db = repository.supabase
        modules = patch.dict(sys.modules, {"config": config, "news.repository": repository})
        modules.start()
        self.addCleanup(modules.stop)
        sys.modules.pop("trader.portfolio", None)
        self.portfolio = importlib.import_module("trader.portfolio")
        self.addCleanup(sys.modules.pop, "trader.portfolio", None)
        self.broker = patch.object(self.portfolio, "request", side_effect=self.respond).start()
        self.addCleanup(patch.stopall)

    market_open = True

    def respond(self, method, path, params=None):
        return {"/account": ACCOUNT, "/positions": [], "/account/portfolio/history": {},
                "/clock": {"is_open": self.market_open}}[path]

    def latest(self, seconds_ago):
        captured = datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)
        query = self.db.table.return_value.select.return_value.order.return_value.limit.return_value
        query.execute.return_value.data = [{"captured_at": captured.isoformat()}]

    def inserts(self):
        return self.db.table.return_value.insert.call_count

    def test_open_market_snapshot_waits_five_minutes(self):
        self.latest(299)
        self.portfolio.capture_portfolio()
        self.assertEqual(self.inserts(), 0)
        self.latest(301)
        self.portfolio.capture_portfolio()
        self.assertEqual(self.inserts(), 1)

    def test_closed_market_snapshot_waits_an_hour_using_broker_clock(self):
        self.market_open = False
        self.latest(3599)
        self.portfolio.capture_portfolio()
        self.assertEqual(self.inserts(), 0)
        self.assertIn(("GET", "/clock"), [call.args[:2] for call in self.broker.call_args_list])
        self.latest(3601)
        self.portfolio.capture_portfolio()
        self.assertEqual(self.inserts(), 1)

    def test_first_snapshot_is_written_without_waiting(self):
        self.db.table.return_value.select.return_value.order.return_value.limit.return_value.execute.return_value.data = []
        self.market_open = False
        self.portfolio.capture_portfolio()
        self.assertEqual(self.inserts(), 1)


if __name__ == "__main__":
    unittest.main()
