import importlib
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch


class ReanalyzeTests(unittest.TestCase):
    def setUp(self):
        config = ModuleType("config")
        config.settings = SimpleNamespace(supabase_url="http://localhost", supabase_secret_key="test", database_timeout_seconds=15)
        repository = ModuleType("news.repository")
        self.db = repository.supabase = MagicMock()
        modules = patch.dict(sys.modules, {"config": config, "news.repository": repository})
        modules.start()
        self.addCleanup(modules.stop)
        sys.modules.pop("core.reanalyze", None)
        self.module = importlib.import_module("core.reanalyze")
        self.addCleanup(sys.modules.pop, "core.reanalyze", None)
        events = (self.db.table.return_value.select.return_value.eq.return_value.order.return_value
                  .limit.return_value.execute.return_value)
        events.data = [{"id": "e", "ticker": "AMD", "title": "AMD earnings beat", "summary": "AMD earnings beat",
                        "event_type": "earnings", "awaiting_signal": False}]
        self.snapshot = {"id": "s", "captured_at": "2026-11-04T15:00:00+00:00", "volatility": .2}
        patch.object(self.module, "get_snapshot", side_effect=lambda _id: dict(self.snapshot)).start()
        patch.object(self.module, "as_first_scored", side_effect=lambda event: {**event, "title": "As first scored"}).start()
        self.score = patch.object(self.module, "score_signal", return_value={}).start()
        self.save = patch.object(self.module, "save_signal").start()
        self.addCleanup(patch.stopall)

    def test_unchanged_inputs_are_not_rescored(self):
        with patch.object(self.module, "get_features", return_value={"volatility": .2}):
            self.assertEqual(self.module.reanalyze(1), 0)
        self.score.assert_not_called()
        self.db.table.return_value.update.assert_not_called()

    def test_changed_features_are_saved_and_rescored(self):
        with patch.object(self.module, "get_features", return_value={"volatility": .3}):
            self.assertEqual(self.module.reanalyze(1), 1)
        self.db.table.return_value.update.assert_called_once_with({"volatility": .3})
        self.save.assert_called_once()
        self.assertEqual(self.score.call_args.args[0]["title"], "As first scored")


if __name__ == "__main__":
    unittest.main()
