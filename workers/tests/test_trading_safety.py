"""Trading safety after the database-load changes.

Entries are blocked whenever the trader cannot prove its view of exposure
is complete, reconciliation and exits never depend on database health
heuristics, and broker submissions are never retried by persistence retries.
"""
import inspect
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from test_schedule import FakeTable, TradingScheduleTests, settings


class TradingSafetyTests(unittest.TestCase):
    setUp = TradingScheduleTests.setUp

    def run_cycle(self, positions=(), orders=(), broker_positions=(), open_orders=(), signals=(), degraded=False):
        log = []
        tables = {"positions": list(positions),
                  "orders": lambda filters: list(orders),
                  "signals": lambda filters: list(signals)}
        db = MagicMock()
        db.table.side_effect = lambda name: FakeTable(name, tables[name], log)
        responses = {"/clock": {"is_open": True}, "/account": {"cash": "10000", "buying_power": "10000"},
                     "/orders": list(open_orders), "/positions": list(broker_positions)}
        self.trader.settings = settings(paper_trading_enabled=True, max_signal_age_seconds=900,
                                        max_quote_age_seconds=120, max_holding_days=5, stop_loss_fraction=.05,
                                        take_profit_fraction=.1, max_open_positions=5, min_signal_score=60,
                                        min_profit_probability=.6)
        with (
            patch.object(self.trader, "supabase", db),
            patch.object(self.trader, "reconcile_orders", return_value=1) as reconcile,
            patch.object(self.trader.broker, "request", side_effect=lambda m, p, **k: responses.get(p, {})) as broker,
            patch.object(self.trader, "get_latest_quote",
                         return_value={"price": 100, "observed_at": datetime.now(timezone.utc).isoformat()}),
            patch.object(self.trader, "reserve_order", return_value=None) as reserve,
            patch.object(self.trader, "send_reserved_order"),
            patch.object(self.trader, "record_skips") as skips,
            patch.object(self.trader, "record_bulk_skips") as bulk,
            patch("core.db_metrics.degraded", return_value=degraded),
        ):
            self.trader.trading_cycle()
        return {"log": log, "reconcile": reconcile, "reserve": reserve, "broker": broker, "skips": skips, "bulk": bulk}

    def signal_queries(self, result):
        return [filters for name, filters in result["log"] if name == "signals"
                and any(m == "select" and "direction" in args[0] for m, args in filters)]

    def position(self, ticker="AAA", quantity=2):
        return {"entry_order_id": "e1", "ticker": ticker, "quantity": quantity, "avg_entry_price": 100,
                "opened_at": datetime.now(timezone.utc).isoformat()}

    def test_unresolvable_exit_blocks_new_entries(self):
        # positions.entry_order_id is a foreign key, so this only happens if
        # the batched lookup misses; the cycle must fail closed for entries.
        with patch.object(self.trader, "exit_reason", return_value="stop_loss"), self.assertLogs("trader.trader", "WARNING"):
            result = self.run_cycle(positions=[self.position()], orders=[],
                                    broker_positions=[{"symbol": "AAA", "qty": "2"}])
        self.assertEqual(self.signal_queries(result), [], "no entry candidates are even loaded")
        result["reserve"].assert_not_called()

    def test_broker_position_mismatch_blocks_new_entries(self):
        entry = {"id": "e1", "purpose": "entry", "status": "filled", "signal_id": "s", "broker_order_id": "b",
                 "entry_order_id": None, "ticker": "AAA"}
        result = self.run_cycle(positions=[self.position(quantity=2)], orders=[entry],
                                broker_positions=[{"symbol": "AAA", "qty": "1"}])
        self.assertEqual(self.signal_queries(result), [])
        result["reserve"].assert_not_called()

    def test_possibly_truncated_open_order_list_blocks_new_entries(self):
        open_orders = [{"symbol": "T%d" % i} for i in range(500)]
        result = self.run_cycle(open_orders=open_orders)
        self.assertEqual(self.signal_queries(result), [])

    def test_degraded_database_does_not_skip_reconciliation_or_exits(self):
        entry = {"id": "e1", "purpose": "entry", "status": "filled", "signal_id": "s", "broker_order_id": "b",
                 "entry_order_id": None, "ticker": "AAA"}
        with patch.object(self.trader, "exit_reason", return_value="stop_loss") as exit_reason:
            result = self.run_cycle(positions=[self.position()], orders=[entry],
                                    broker_positions=[{"symbol": "AAA", "qty": "2"}], degraded=True)
        result["reconcile"].assert_called_once()
        exit_reason.assert_called_once()
        self.assertEqual(result["reserve"].call_args.args[3], "stop_loss")

    def test_unordered_signals_get_a_reason(self):
        now = datetime.now(timezone.utc).isoformat()
        signal = {"id": "s1", "ticker": "AAA", "score": 75, "probability_profit": .7, "expected_return": .01,
                  "model_version": "normal-log-returns-v1", "direction": "long", "strategy_version": "v1",
                  "news_event": {"provider": "alpaca", "published_at": now}, "market_snapshot": {"price_observed_at": now}}
        result = self.run_cycle(signals=[signal, {**signal, "id": "s2", "score": 10}],
                                open_orders=[{"symbol": "AAA"}])
        result["skips"].assert_called_once_with({"s1": "ticker_in_use", "s2": "score_too_low"})
        result = self.run_cycle(open_orders=[{"symbol": "T%d" % i} for i in range(500)])
        self.assertEqual(result["bulk"].call_args.args[0], "entries_paused")

    def test_stale_live_entries_are_cancelled_after_batched_lookup(self):
        old = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        intent = {"id": "i1", "purpose": "entry", "status": "accepted", "signal_id": "s1", "broker_order_id": "b1",
                  "ticker": "AAA", "entry_order_id": None}
        signals = [{"id": "s1", "news_event": {"published_at": old}}]
        result = self.run_cycle(orders=[intent], signals=signals)
        deletes = [c.args[1] for c in result["broker"].call_args_list if c.args[0] == "DELETE"]
        self.assertEqual(deletes, ["/orders/b1"])

    def test_trader_never_uses_persistence_retries_or_api_cache(self):
        import trader.repository as repository
        import trader.reconcile as reconcile
        for module in (self.trader, repository, reconcile):
            source = inspect.getsource(module)
            self.assertNotIn("retry_persistence", source)
            self.assertNotIn("degraded(", source)
            self.assertNotIn("cached(", source)
