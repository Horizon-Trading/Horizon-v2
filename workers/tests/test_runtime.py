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


if __name__ == "__main__":
    unittest.main()
