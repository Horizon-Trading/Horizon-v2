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
        config.settings = SimpleNamespace(paper_trading_enabled=True, portfolio_open_interval_seconds=300,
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
        self.portfolio._clock = None
        self.addCleanup(sys.modules.pop, "trader.portfolio", None)
        self.broker = patch.object(self.portfolio, "request", side_effect=self.respond).start()
        self.addCleanup(patch.stopall)

    market_open = True

    def respond(self, method, path, params=None):
        return {"/account": ACCOUNT, "/positions": [], "/account/portfolio/history": {},
                "/clock": {"is_open": self.market_open, "next_open": "2099-01-01T14:30:00Z",
                           "next_close": "2099-01-01T21:00:00Z"}}[path]

    def latest(self, seconds_ago):
        self.portfolio._clock = None
        self.portfolio._last_capture = datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)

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

    def test_latest_capture_is_read_from_database_once(self):
        query = self.db.table.return_value.select.return_value.order.return_value.limit.return_value
        captured = datetime.now(timezone.utc) - timedelta(seconds=10)
        query.execute.return_value.data = [{"captured_at": captured.isoformat()}]
        for _ in range(3):
            self.portfolio.capture_portfolio()
        self.assertEqual(query.execute.call_count, 1)
        self.assertEqual(self.inserts(), 0)

    def test_closed_clock_is_cached_until_next_open(self):
        self.market_open = False
        for seconds in (400, 500, 600):
            self.portfolio._last_capture = datetime.now(timezone.utc) - timedelta(seconds=seconds)
            self.portfolio.capture_portfolio()
        clock_calls = [call for call in self.broker.call_args_list if call.args[1] == "/clock"]
        self.assertEqual(len(clock_calls), 1)
        self.assertEqual(self.inserts(), 0)

    def test_disabled_execution_reports_hourly_without_clock_requests(self):
        self.settings.paper_trading_enabled = False
        self.latest(600)
        self.portfolio.capture_portfolio()
        self.assertEqual(self.inserts(), 0)
        self.assertEqual(self.broker.call_count, 0)
        self.latest(3601)
        self.portfolio.capture_portfolio()
        self.assertEqual(self.inserts(), 1)

    def test_unchanged_history_is_not_stored_again(self):
        self.portfolio._last_history = None
        rows = []
        self.db.table.return_value.insert.side_effect = lambda row: rows.append(row) or MagicMock()
        for _ in range(2):
            self.latest(4000)
            self.portfolio.capture_portfolio()
        self.assertIn("history", rows[0])
        self.assertNotIn("history", rows[1])


if __name__ == "__main__":
    unittest.main()
