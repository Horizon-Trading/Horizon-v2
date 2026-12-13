import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

from core import runtime


class StatusThrottleTests(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        repository = ModuleType("news.repository")
        repository.supabase = self.db
        config = ModuleType("config")
        config.settings = SimpleNamespace(heartbeat_interval_seconds=300)
        modules = patch.dict(sys.modules, {"news.repository": repository, "config": config})
        modules.start()
        self.addCleanup(modules.stop)
        runtime._written.clear()
        self.addCleanup(runtime._written.clear)

    def writes(self):
        return self.db.table.return_value.upsert.call_count

    def test_unchanged_heartbeat_waits_for_interval(self):
        with patch.object(runtime.time, "monotonic", side_effect=[0, 30, 299, 300]):
            for _ in range(4):
                runtime.record_status("recovery", "ok")
        self.assertEqual(self.writes(), 2)

    def test_status_changes_and_errors_are_written_immediately(self):
        with patch.object(runtime.time, "monotonic", side_effect=[0, 1, 2, 3, 4]):
            runtime.record_status("paper_trader", "disabled")
            runtime.record_status("paper_trader", "error", "ReadTimeout")
            runtime.record_status("paper_trader", "error", "ConnectError")
            runtime.record_status("paper_trader", "error", "ConnectError")
            runtime.record_status("paper_trader", "disabled")
        self.assertEqual(self.writes(), 4)

    def test_failed_write_is_retried_next_cycle(self):
        self.db.table.return_value.upsert.return_value.execute.side_effect = [RuntimeError(), None]
        with patch.object(runtime.time, "monotonic", side_effect=[0, 30]):
            runtime.record_status("recovery", "ok")
            runtime.record_status("recovery", "ok")
        self.assertEqual(self.writes(), 2)


class ExclusiveRunTests(unittest.TestCase):
    def test_overlapping_run_is_skipped_and_lock_released(self):
        import threading

        started, release = threading.Event(), threading.Event()
        calls = []

        def slow():
            calls.append("slow")
            started.set()
            release.wait(5)

        worker = threading.Thread(target=runtime.run_exclusive, args=("cycle", slow))
        worker.start()
        started.wait(5)
        self.assertFalse(runtime.run_exclusive("cycle", lambda: calls.append("overlap")))
        self.assertTrue(runtime.run_exclusive("other", lambda: calls.append("other")))
        release.set()
        worker.join(5)
        self.assertTrue(runtime.run_exclusive("cycle", lambda: calls.append("next")))
        self.assertEqual(calls, ["slow", "other", "next"])

    def test_failure_releases_lock(self):
        with self.assertRaises(RuntimeError):
            runtime.run_exclusive("failing", lambda: (_ for _ in ()).throw(RuntimeError()))
        self.assertTrue(runtime.run_exclusive("failing", lambda: None))


if __name__ == "__main__":
    unittest.main()
