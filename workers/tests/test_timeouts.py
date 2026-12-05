"""Timeouts, backoff bounds and retry exhaustion."""
import importlib
import sys
import unittest
from datetime import datetime, timezone
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx

from core.retry import backoff_delay, retry_persistence


class RetryExhaustionTests(unittest.TestCase):
    def test_persistence_gives_up_after_three_bounded_attempts(self):
        errors = [httpx.ReadTimeout("slow"), httpx.ConnectError("refused"), httpx.ReadTimeout("still slow")]
        operation = MagicMock(side_effect=errors)
        with patch("core.retry.time.sleep") as sleep, patch("core.db_metrics.degraded", return_value=False):
            with self.assertRaises(httpx.ReadTimeout) as raised:
                retry_persistence(operation)
        self.assertIs(raised.exception, errors[-1], "the final error is reported")
        self.assertEqual(operation.call_count, 3)
        delays = [call.args[0] for call in sleep.call_args_list]
        self.assertEqual(len(delays), 2)
        self.assertTrue(all(0 < delay <= 4 for delay in delays))
        self.assertLessEqual(sum(delays), 3, "a write never waits more than ~3 s in total")


class BackoffBoundTests(unittest.TestCase):
    def test_extreme_failure_counts_stay_within_bounds(self):
        for failures in (1, 10, 16, 17, 1000, 10**9):
            for jitter in (0.0, 0.5, 0.999999):
                delay = backoff_delay(failures, 30, 600, rng=lambda: jitter)
                self.assertLessEqual(delay, 600)
                self.assertGreaterEqual(delay, min(600, 30 * 2 ** min(failures, 16)) / 2)

    def test_no_failures_means_the_normal_interval(self):
        self.assertEqual(backoff_delay(0, 30, 600, rng=lambda: 0), 30)


class RetryScheduleTests(unittest.TestCase):
    def setUp(self):
        config = ModuleType("config")
        config.settings = SimpleNamespace(supabase_url="http://localhost", supabase_secret_key="t",
                                          database_timeout_seconds=15)
        self.create = patch("supabase.create_client", return_value=MagicMock())
        self.create_client = self.create.start()
        self.addCleanup(self.create.stop)
        modules = patch.dict(sys.modules, {"config": config})
        modules.start()
        self.addCleanup(modules.stop)
        sys.modules.pop("news.repository", None)
        self.repository = importlib.import_module("news.repository")
        self.addCleanup(sys.modules.pop, "news.repository", None)

    def delays(self, record, attempts_key, due_key, attempts):
        delays = []
        for attempt in attempts:
            self.repository.supabase.reset_mock()
            before = datetime.now(timezone.utc)
            record({"id": "e", attempts_key: attempt}, *(["Error"] if record is self.repository.record_signal_failure else []))
            update = self.repository.supabase.table.return_value.update.call_args.args[0]
            due = datetime.fromisoformat(update[due_key])
            delays.append(round((due - before).total_seconds() / 10) * 10)
        return delays

    def test_snapshot_retries_back_off_to_thirty_minutes(self):
        self.assertEqual(self.delays(self.repository.record_snapshot_attempt, "snapshot_attempts",
                                     "next_snapshot_attempt_at", [0, 1, 2, 3, 4, 8]),
                         [30, 60, 120, 240, 480, 1800])

    def test_signal_retries_back_off_to_one_hour(self):
        self.assertEqual(self.delays(self.repository.record_signal_failure, "signal_attempts",
                                     "next_signal_attempt_at", [0, 1, 4, 10]),
                         [60, 120, 960, 3600])

    def test_database_client_timeout_comes_from_settings(self):
        options = self.create_client.call_args.kwargs["options"]
        self.assertEqual(options.postgrest_client_timeout, 15)
