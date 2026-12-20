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
                                          portfolio_history_refresh_seconds=3600, portfolio_history_enabled=True,
                                          portfolio_unchanged_max_seconds=21600,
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
        self.portfolio._history_checked = None
        self.portfolio._last_written = None
        self.addCleanup(sys.modules.pop, "trader.portfolio", None)
        self.broker = patch.object(self.portfolio, "request", side_effect=self.respond).start()
        self.addCleanup(patch.stopall)

    market_open = True

    def respond(self, method, path, params=None):
        return {"/account": ACCOUNT, "/positions": [], "/account/activities": [], "/account/portfolio/history": {},
                "/clock": {"is_open": self.market_open, "next_open": "2099-01-01T14:30:00Z",
                           "next_close": "2099-01-01T21:00:00Z"}}[path]

    def latest(self, seconds_ago, keep_written=False):
        self.portfolio._clock = None
        if not keep_written:
            self.portfolio._last_written = None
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

    def holdings(self, positions, quote):
        now = datetime(2026, 12, 1, 15, tzinfo=timezone.utc)
        with patch.object(self.portfolio, "get_latest_quote", side_effect=quote), \
             patch.object(self.portfolio, "market_open", return_value=self.market_open):
            return self.portfolio.value_holdings(positions, now)

    def test_holdings_use_dated_prices_and_flag_old_ones(self):
        times = {"NEW": "2026-12-01T14:50:00Z", "OLD": "2026-12-01T14:00:00Z"}

        def quote(symbol):
            return {"price": 10.5, "observed_at": times[symbol]}

        positions = [{"symbol": "NEW", "qty": "2"}, {"symbol": "OLD", "qty": "1"}]
        self.assertEqual(self.holdings(positions, quote), {"holdings": "31.5", "stale_marks": 1, "missing_marks": 0})
        self.market_open = False
        self.assertEqual(self.holdings(positions, quote)["stale_marks"], 0, "last session's price is right overnight")

    def test_undated_and_missing_prices_are_distinguished(self):
        with self.assertLogs("trader.portfolio", "WARNING"):
            result = self.holdings([{"symbol": "A", "qty": "2", "current_price": "5"}], TimeoutError())
            self.assertEqual(result, {"holdings": "10", "stale_marks": 1, "missing_marks": 0})
            result = self.holdings([{"symbol": "A", "qty": "2", "current_price": None}], TimeoutError())
        self.assertEqual(result, {"holdings": None, "stale_marks": 0, "missing_marks": 1})

    def test_new_deposits_are_stored_once(self):
        self.portfolio._known_flows = None
        self.db.table.return_value.select.return_value.order.return_value.limit.return_value.execute.return_value.data = [
            {"id": "old", "occurred_on": "2026-12-01"}]
        listed = [{"id": "old", "activity_type": "CSD", "date": "2026-12-01", "net_amount": "5"},
                  {"id": "new", "activity_type": "CSW", "date": "2026-12-02", "net_amount": "-3"},
                  {"id": "void", "activity_type": "CSD", "date": "2026-12-02", "net_amount": "9", "status": "canceled"}]
        self.broker.side_effect = lambda method, path, params=None: listed
        for _ in range(2):
            self.portfolio.save_cash_flows()
        self.assertEqual(self.broker.call_args_list[0].kwargs["params"]["after"], "2026-11-24")
        upsert = self.db.table.return_value.upsert
        upsert.assert_called_once()
        self.assertEqual(upsert.call_args.args[0],
                         [{"id": "new", "kind": "CSW", "occurred_on": "2026-12-02", "amount": "-3"}])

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

    def test_history_is_normalized_once_and_not_copied_into_snapshots(self):
        self.portfolio._last_history = None
        history = {"timeframe": "1D", "base_value": 100, "timestamp": [1762300800, 1762387200, True],
                   "equity": [100, 101.5], "profit_loss": [0, 1.5], "profit_loss_pct": [0, float("nan")]}
        self.respond = lambda method, path, params=None: (
            history if path == "/account/portfolio/history" else PortfolioCaptureTests.respond(self, method, path, params))
        self.broker.side_effect = self.respond
        snapshots = []
        self.db.table.return_value.insert.side_effect = lambda row: snapshots.append(row) or MagicMock()
        for _ in range(2):
            self.latest(4000)
            self.portfolio.capture_portfolio()
        self.assertTrue(all("history" not in row for row in snapshots))
        upsert = self.db.table.return_value.upsert
        self.assertEqual(upsert.call_count, 1)
        rows = upsert.call_args.args[0]
        self.assertEqual(upsert.call_args.kwargs, {"on_conflict": "timeframe,observed_at"})
        self.assertEqual([row["observed_at"] for row in rows],
                         ["2025-11-05T00:00:00+00:00", "2025-11-06T00:00:00+00:00"])
        self.assertEqual(rows[1]["equity"], 101.5)
        self.assertIsNone(rows[1]["profit_loss_pct"])
        self.assertEqual(len({row["refreshed_at"] for row in rows}), 1)

    def test_history_is_requested_at_most_once_per_refresh_interval(self):
        for _ in range(3):
            self.latest(301)
            self.portfolio.capture_portfolio()
        history_calls = [c for c in self.broker.call_args_list if c.args[1] == "/account/portfolio/history"]
        self.assertEqual(self.inserts(), 3)
        self.assertEqual(len(history_calls), 1)
        self.portfolio._history_checked -= timedelta(seconds=3600)
        self.latest(301)
        self.portfolio.capture_portfolio()
        history_calls = [c for c in self.broker.call_args_list if c.args[1] == "/account/portfolio/history"]
        self.assertEqual(len(history_calls), 2)

    def history_responses(self, *series):
        responses = iter(series)
        def respond(method, path, params=None):
            if path == "/account/portfolio/history":
                value = next(responses)
                if isinstance(value, Exception):
                    raise value
                return value
            return PortfolioCaptureTests.respond(self, method, path, params)
        self.broker.side_effect = respond

    def test_changed_history_is_stored_and_identical_history_is_not(self):
        self.portfolio._last_history = None
        first = {"timestamp": [1762300800], "equity": [100], "profit_loss_pct": [0], "base_value": 100}
        second = {**first, "timestamp": [1762300800, 1762387200], "equity": [100, 101], "profit_loss_pct": [0, .01]}
        self.history_responses(first, first, second)
        for _ in range(3):
            self.portfolio._history_checked = None
            self.latest(4000)
            self.portfolio.capture_portfolio()
        self.assertEqual(self.db.table.return_value.upsert.call_count, 2)

    def test_failed_history_is_reported_retried_and_does_not_block_snapshots(self):
        self.portfolio._last_history = None
        rows = []
        self.db.table.return_value.insert.side_effect = lambda row: rows.append(row) or MagicMock()
        self.history_responses(RuntimeError("broker down"), {"timestamp": [1762300800], "equity": [100],
                                                              "profit_loss_pct": [0], "base_value": 100})
        with self.assertLogs("trader.portfolio", "WARNING"):
            self.latest(4000)
            self.portfolio.capture_portfolio()
        self.assertEqual(rows[0]["history_error"], "RuntimeError")
        self.assertIsNone(self.portfolio._history_checked, "a failed refresh is retried next capture")
        self.latest(4000)
        self.portfolio.capture_portfolio()
        self.assertEqual(self.db.table.return_value.upsert.call_count, 1)

    def test_history_refresh_can_be_suspended(self):
        self.settings.portfolio_history_enabled = False
        self.latest(301)
        self.portfolio.capture_portfolio()
        self.assertEqual(self.inserts(), 1, "account snapshots continue")
        self.assertFalse([c for c in self.broker.call_args_list if c.args[1] == "/account/portfolio/history"])

    def test_unchanged_account_is_skipped_until_max_age(self):
        global ACCOUNT
        self.latest(301)
        self.portfolio.capture_portfolio()
        self.latest(301, keep_written=True)
        self.portfolio.capture_portfolio()
        self.assertEqual(self.inserts(), 1)
        self.assertIsNotNone(self.portfolio._last_capture)
        state, written = self.portfolio._last_written
        self.portfolio._last_written = (state, written - timedelta(seconds=21600))
        self.latest(301, keep_written=True)
        self.portfolio.capture_portfolio()
        self.assertEqual(self.inserts(), 2)
        original = ACCOUNT
        ACCOUNT = {**ACCOUNT, "equity": "1001"}
        try:
            self.latest(301, keep_written=True)
            self.portfolio.capture_portfolio()
        finally:
            ACCOUNT = original
        self.assertEqual(self.inserts(), 3)


if __name__ == "__main__":
    unittest.main()
