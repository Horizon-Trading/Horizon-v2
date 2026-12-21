import importlib
import sys
import unittest
from types import ModuleType
from unittest.mock import MagicMock, patch


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        repository = ModuleType("news.repository")
        self.db = repository.supabase = MagicMock()
        modules = patch.dict(sys.modules, {"news.repository": repository})
        modules.start()
        self.addCleanup(modules.stop)
        sys.modules.pop("market_data.benchmark", None)
        self.module = importlib.import_module("market_data.benchmark")
        self.addCleanup(sys.modules.pop, "market_data.benchmark", None)
        self.db.table.return_value.select.return_value.eq.return_value.gte.return_value.execute.return_value.data = [
            {"session_date": "2026-11-20", "close": "500.0"}, {"session_date": "2026-11-23", "close": 501}]

    def update(self, bars):
        with patch.object(self.module, "fetch_daily_bars", return_value={"SPY": bars}) as fetch:
            self.module.update_benchmark()
        return fetch

    def test_only_new_or_corrected_closes_are_written_once_a_day(self):
        bars = [{"t": f"2026-11-{day}T05:00:00Z", "c": close} for day, close in ((20, 500), (23, 502), (24, 503))]
        self.update([*bars, {"t": "2999-01-01T05:00:00Z", "c": 1}])
        rows = self.db.table.return_value.upsert.call_args.args[0]
        self.assertEqual([(row["session_date"], row["close"]) for row in rows], [("2026-11-23", 502), ("2026-11-24", 503)])
        self.update(bars).assert_not_called()

    def test_an_empty_answer_is_retried_not_recorded(self):
        with self.assertRaises(ValueError):
            self.update([])
        self.db.table.return_value.upsert.assert_not_called()
        self.assertIsNone(self.module._updated_on)


if __name__ == "__main__":
    unittest.main()
