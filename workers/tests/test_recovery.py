import importlib
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch


class Killed(BaseException):
    """Stands in for the process dying mid-operation (not caught as Exception)."""


class FeatureRecoveryTests(unittest.TestCase):
    def setUp(self):
        config = ModuleType("config")
        config.settings = SimpleNamespace(supabase_url="http://localhost", supabase_secret_key="test", database_timeout_seconds=15)
        repository = ModuleType("news.repository")
        self.db = repository.supabase = MagicMock()
        modules = patch.dict(sys.modules, {"config": config, "news.repository": repository})
        modules.start()
        self.addCleanup(modules.stop)
        sys.modules.pop("core.recovery", None)
        self.recovery = importlib.import_module("core.recovery")
        self.addCleanup(sys.modules.pop, "core.recovery", None)
        known = patch.object(self.recovery, "as_first_scored", side_effect=lambda event: {**event, "title": "As first scored"})
        known.start()
        self.addCleanup(known.stop)
        self.query = (self.db.table.return_value.select.return_value.eq.return_value.lt.return_value
                      .lte.return_value.order.return_value.order.return_value.limit.return_value)

    def snapshot(self, **overrides):
        row = {"id": "s1", "news_event_id": "e1", "ticker": "AMD", "price": 10, "captured_at": "2026-11-04T15:00:00+00:00",
               "feature_attempts": 0, "news_event": {"id": "e1", "provider": "alpaca", "ticker": "AMD", "title": "T"}}
        row.update(overrides)
        return row

    def updates(self):
        return [call.args[0] for call in self.db.table.return_value.update.call_args_list]

    def test_query_targets_pending_work_and_avoids_payloads(self):
        self.query.execute.return_value.data = []
        self.recovery.recover_features()
        select = self.db.table.return_value.select.call_args.args[0]
        self.assertNotIn("*", select)
        self.assertNotIn("raw_data", select)
        self.assertNotIn("feature_data", select)
        self.db.table.return_value.select.return_value.eq.assert_called_once_with("awaiting_features", True)

    def test_success_completes_feature_work_and_rescores(self):
        self.query.execute.return_value.data = [self.snapshot()]
        with patch.object(self.recovery, "get_features", return_value={"volatility": .2}), \
             patch.object(self.recovery, "score_signal", return_value={"score": 1}) as score, \
             patch.object(self.recovery, "save_signal") as save:
            self.recovery.recover_features()
        self.assertEqual(self.updates()[0]["feature_attempts"], 1)
        self.assertEqual(self.updates()[1], {"volatility": .2, "awaiting_features": False})
        self.assertNotIn("news_event", score.call_args.args[1])
        self.assertEqual(score.call_args.args[0]["title"], "As first scored")
        save.assert_called_once_with({"score": 1})

    def test_failure_keeps_work_pending_with_attempt_recorded(self):
        self.query.execute.return_value.data = [self.snapshot(feature_attempts=2)]
        with patch.object(self.recovery, "get_features", side_effect=TimeoutError()), \
             patch.object(self.recovery, "save_signal") as save:
            self.recovery.recover_features()
        self.assertEqual(len(self.updates()), 1)
        self.assertEqual(self.updates()[0]["feature_attempts"], 3)
        save.assert_not_called()

    def test_kill_during_calculation_leaves_attempt_counted_and_work_pending(self):
        self.query.execute.return_value.data = [self.snapshot(feature_attempts=1)]
        with patch.object(self.recovery, "get_features", side_effect=Killed()):
            with self.assertRaises(Killed):
                self.recovery.recover_features()
        self.assertEqual(len(self.updates()), 1, "only the pre-written attempt reached the database")
        self.assertEqual(self.updates()[0]["feature_attempts"], 2)
        self.assertNotIn("awaiting_features", self.updates()[0])

    def test_non_provider_snapshot_leaves_queue(self):
        self.query.execute.return_value.data = [self.snapshot(news_event={"provider": "seed"})]
        self.recovery.recover_features()
        self.assertEqual(self.updates(), [{"awaiting_features": False}])


class SnapshotFlagTests(unittest.TestCase):
    def test_complete_features_are_not_queued_for_recovery(self):
        config = ModuleType("config")
        config.settings = SimpleNamespace(supabase_url="http://localhost", supabase_secret_key="test", database_timeout_seconds=15)
        with patch.dict(sys.modules, {"config": config}), patch("supabase.create_client", return_value=MagicMock()):
            sys.modules.pop("market_data.repository", None)
            repository = importlib.import_module("market_data.repository")
            sys.modules.pop("market_data.repository", None)
        rows = []
        db = MagicMock()
        db.table.return_value.upsert.side_effect = lambda row, **kwargs: rows.append(row) or MagicMock()
        with patch.object(repository, "supabase", db):
            for status in ("complete", "insufficient_history", "unavailable", None):
                repository.save_snapshot("e", {"price": 1, "feature_data": {"status": status} if status else {}})
        self.assertEqual([row["awaiting_features"] for row in rows], [False, False, True, True])


if __name__ == "__main__":
    unittest.main()
