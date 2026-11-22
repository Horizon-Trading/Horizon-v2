"""Scheduling regressions: trading stays responsive while other work slows down."""
import asyncio
import importlib
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx


def settings(**overrides):
    values = dict(
        supabase_url="http://localhost", supabase_secret_key="test", alpaca_api_key_id="test",
        alpaca_api_secret_key="test", alpaca_data_url="https://data.alpaca.markets/v2",
        alpaca_paper_url="https://paper-api.alpaca.markets/v2", paper_trading_enabled=False,
        trading_interval_seconds=30, recovery_interval_seconds=300,
        heartbeat_interval_seconds=300, failure_backoff_max_seconds=600,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


class StopLoop(Exception):
    pass


class TradingScheduleTests(unittest.TestCase):
    def setUp(self):
        config = ModuleType("config")
        config.settings = settings()
        repository = ModuleType("news.repository")
        repository.supabase = MagicMock()
        modules = patch.dict(sys.modules, {"config": config, "news.repository": repository})
        modules.start()
        self.addCleanup(modules.stop)
        for name in [name for name in sys.modules if name.startswith("trader.")]:
            sys.modules.pop(name)
        self.trader = importlib.import_module("trader.trader")
        self.addCleanup(lambda: [sys.modules.pop(n) for n in list(sys.modules) if n.startswith("trader.")])

    def sleeps(self, cycle_effects):
        delays = []

        async def fake_sleep(delay):
            delays.append(delay)
            if len(delays) == len(cycle_effects):
                raise StopLoop()

        with (
            patch.object(self.trader, "trading_cycle", side_effect=cycle_effects),
            patch.object(self.trader, "record_status"),
            patch.object(self.trader.asyncio, "sleep", fake_sleep),
            patch("core.retry.random.random", return_value=1.0),
        ):
            with self.assertRaises(StopLoop):
                asyncio.run(self.trader.run_trader())
        return delays

    def test_healthy_trading_keeps_thirty_second_cycle(self):
        self.assertEqual(self.sleeps([None, None, None]), [30, 30, 30])

    def test_transient_failures_back_off_but_cap_at_five_minutes(self):
        failure = httpx.ConnectError("database unavailable")
        delays = self.sleeps([failure] * 6 + [None])
        self.assertEqual(delays, [60, 120, 240, 300, 300, 300, 30])

    def test_non_transient_failure_does_not_slow_trading(self):
        self.assertEqual(self.sleeps([ValueError("bad row"), None]), [30, 30])


class DisabledTradingTests(unittest.TestCase):
    setUp = TradingScheduleTests.setUp

    def test_disabled_trading_without_exposure_stops_polling_orders(self):
        self.trader.settings = settings(paper_trading_enabled=False, portfolio_closed_interval_seconds=3600)
        self.trader._disabled_idle_until = 0.0
        with patch.object(self.trader, "reconcile_orders", return_value=0) as reconcile, \
             patch.object(self.trader.broker, "request") as broker:
            for _ in range(5):
                self.trader.trading_cycle()
        self.assertEqual(reconcile.call_count, 1)
        broker.assert_not_called()

    def test_disabled_trading_keeps_reconciling_existing_orders(self):
        self.trader.settings = settings(paper_trading_enabled=False, portfolio_closed_interval_seconds=3600)
        self.trader._disabled_idle_until = 0.0
        with patch.object(self.trader, "reconcile_orders", return_value=2) as reconcile, \
             patch.object(self.trader.broker, "request") as broker:
            for _ in range(3):
                self.trader.trading_cycle()
        self.assertEqual(reconcile.call_count, 3)
        broker.assert_not_called()


class AdaptiveRecoveryTests(unittest.TestCase):
    def setUp(self):
        config = ModuleType("config")
        config.settings = settings(recovery_busy_interval_seconds=30, recovery_batch_size=20)
        stream = ModuleType("news.stream")
        stream.stream_news = MagicMock()
        modules = patch.dict(sys.modules, {"config": config, "news.stream": stream})
        modules.start()
        self.addCleanup(modules.stop)
        client = patch("supabase.create_client", return_value=MagicMock())
        client.start()
        self.addCleanup(client.stop)
        prefixes = ("core.run", "trader.", "news.process", "news.repository", "core.recovery",
                    "market_data.repository", "signals.repository")
        for name in [n for n in sys.modules if n.startswith(prefixes)]:
            sys.modules.pop(name)
        self.run_module = importlib.import_module("core.run")
        self.addCleanup(lambda: [sys.modules.pop(n) for n in list(sys.modules) if n.startswith(prefixes)])

    def interval_after(self, snapshots, features):
        with (
            patch.object(self.run_module, "recover_snapshots", return_value=snapshots),
            patch.object(self.run_module, "recover_features", return_value=features),
            patch.object(self.run_module, "record_status"),
        ):
            self.run_module.recovery_cycle()
        return self.run_module.recovery_interval()

    def test_empty_queues_use_idle_interval(self):
        self.assertEqual(self.interval_after(0, 0), 300)

    def test_due_work_uses_busy_interval_until_drained(self):
        self.assertEqual(self.interval_after(3, 0), 30)
        self.assertEqual(self.interval_after(0, 1), 30)
        self.assertEqual(self.interval_after(0, 0), 300)

    def test_periodic_runner_reads_interval_after_each_cycle(self):
        from core import schedule
        outcomes, delays = iter([True, False]), []
        state = {"busy": False}

        def cycle():
            state["busy"] = next(outcomes)

        async def fake_sleep(delay):
            delays.append(delay)
            if len(delays) == 2:
                raise StopLoop()

        with patch.object(schedule.asyncio, "sleep", fake_sleep):
            with self.assertRaises(StopLoop):
                asyncio.run(schedule.run_periodic("adaptive", cycle, lambda: 30 if state["busy"] else 300, 600))
        self.assertEqual(delays, [30, 300])


if __name__ == "__main__":
    unittest.main()


class TraderQueryShapeTests(unittest.TestCase):
    setUp = TradingScheduleTests.setUp

    def test_trader_queries_select_only_needed_fields(self):
        self.assertNotIn("*", self.trader.JOIN)
        self.assertNotIn("analysis,", self.trader.JOIN + ",")
        self.assertIn("direction:analysis->>direction", self.trader.JOIN)
        for field in ("client_order_id", "status", "submission_attempts", "limit_price", "broker_order_id", "error"):
            self.assertIn(field, self.trader.ORDER_COLUMNS.split(","))

    def test_reshaped_signal_still_qualifies(self):
        from datetime import datetime, timezone
        from trader.decisions import qualifies
        now = datetime(2026, 11, 4, 15, tzinfo=timezone.utc)
        row = {"id": "s", "ticker": "AMD", "score": 75, "probability_profit": .7, "expected_return": .01,
               "model_version": "normal-log-returns-v1", "direction": "long",
               "news_event": {"provider": "alpaca", "source": "benzinga", "published_at": now.isoformat()},
               "market_snapshot": {"price_observed_at": now.isoformat()}}
        row["analysis"] = {"direction": row.pop("direction")}
        rules = settings(max_signal_age_seconds=900, max_quote_age_seconds=120, min_signal_score=60,
                         min_profit_probability=.6)
        self.assertTrue(qualifies(row, now, rules))
