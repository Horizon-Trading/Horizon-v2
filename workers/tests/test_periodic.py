"""Scheduling: shared periodic runner, configured cadences and staleness."""
import asyncio
import os
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx

from config import Settings
from core import schedule


class StopLoop(Exception):
    pass


def run_cycles(outcomes, interval=300, backoff_max=600):
    """Run run_periodic over scripted outcomes (None or an exception); return the sleeps."""
    remaining, delays = iter(outcomes), []

    def cycle():
        outcome = next(remaining)
        if isinstance(outcome, Exception):
            raise outcome

    async def fake_sleep(delay):
        delays.append(delay)
        if len(delays) == len(outcomes):
            raise StopLoop()

    with (
        patch.object(schedule.asyncio, "sleep", fake_sleep),
        patch("core.retry.random.random", return_value=1.0),  # no jitter
        patch("core.schedule.logger"),
    ):
        try:
            asyncio.run(schedule.run_periodic("scheduled-test", cycle, interval, backoff_max))
        except StopLoop:
            pass
    return delays


class PeriodicRunnerTests(unittest.TestCase):
    def test_healthy_cycles_keep_the_interval(self):
        self.assertEqual(run_cycles([None, None, None]), [300, 300, 300])

    def test_transient_failures_back_off_to_the_cap_then_reset(self):
        down = httpx.ConnectError("offline")
        delays = run_cycles([down, down, down, down, None], interval=60, backoff_max=600)
        self.assertEqual(delays, [120, 240, 480, 600, 60])

    def test_non_transient_failures_keep_the_normal_interval(self):
        self.assertEqual(run_cycles([ValueError("bad row"), None]), [300, 300])

    def test_backoff_never_shortens_a_long_interval(self):
        self.assertEqual(run_cycles([httpx.ConnectError("offline")], interval=3600, backoff_max=600), [3600])


class ConfiguredCadenceTests(unittest.TestCase):
    CREDENTIALS = {"supabase_url": "https://example.supabase.co", "supabase_secret_key": "s",
                   "alpaca_api_key_id": "k", "alpaca_api_secret_key": "s"}

    def test_defaults_match_the_performance_targets(self):
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings(_env_file=None, **self.CREDENTIALS)
        self.assertEqual(settings.recovery_interval_seconds, 300)
        self.assertEqual(settings.trading_interval_seconds, 30)
        self.assertEqual(settings.portfolio_open_interval_seconds, 300)
        self.assertEqual(settings.portfolio_closed_interval_seconds, 3600)
        self.assertEqual(settings.heartbeat_interval_seconds, 300)

    def test_every_interval_is_configurable(self):
        overrides = {"RECOVERY_INTERVAL_SECONDS": "600", "RECOVERY_BUSY_INTERVAL_SECONDS": "60",
                     "TRADING_INTERVAL_SECONDS": "60", "PORTFOLIO_OPEN_INTERVAL_SECONDS": "600",
                     "PORTFOLIO_CLOSED_INTERVAL_SECONDS": "7200", "HEARTBEAT_INTERVAL_SECONDS": "900"}
        with patch.dict(os.environ, overrides, clear=True):
            settings = Settings(_env_file=None, **self.CREDENTIALS)
        for name, value in overrides.items():
            self.assertEqual(getattr(settings, name.lower()), int(value), name)


class StalenessTests(unittest.TestCase):
    def test_heartbeat_staleness_allows_one_throttled_interval(self):
        config = ModuleType("config")
        config.settings = SimpleNamespace(heartbeat_interval_seconds=300, recovery_interval_seconds=300,
                                          trading_interval_seconds=30, news_feed_check_seconds=60)
        repository = ModuleType("news.repository")
        repository.supabase = MagicMock()
        with patch.dict(sys.modules, {"config": config, "news.repository": repository}):
            sys.modules.pop("core.health", None)
            from core import health
            sys.modules.pop("core.health", None)
        with patch.object(health, "settings", config.settings):
            self.assertEqual(health.stale_after("recovery"), 720)
            self.assertEqual(health.stale_after("paper_trader"), 450)
            self.assertEqual(health.stale_after("news_stream"), 480)
