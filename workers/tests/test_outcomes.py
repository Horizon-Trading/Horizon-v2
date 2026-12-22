import importlib
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx

# Thanksgiving week 2026: no session on Thursday 26 November.
SESSIONS = [date(2026, 11, day) for day in (20, 23, 24, 25, 27, 30)] + [date(2026, 12, day) for day in (1, 2)]


class OutcomeTests(unittest.TestCase):
    def setUp(self):
        repository = ModuleType("news.repository")
        self.db = repository.supabase = MagicMock()
        modules = patch.dict(sys.modules, {"news.repository": repository})
        modules.start()
        self.addCleanup(modules.stop)
        sys.modules.pop("signals.outcomes", None)
        self.module = importlib.import_module("signals.outcomes")
        self.addCleanup(sys.modules.pop, "signals.outcomes", None)
        self.bars = {day: {"o": 100 + index, "c": 110 + index} for index, day in enumerate(SESSIONS)}

    def measure(self, available, bars=None, sessions=SESSIONS, horizon=5):
        return self.module.measure(datetime.fromisoformat(available), horizon, self.bars if bars is None else bars, sessions)

    def test_reference_is_the_first_open_after_the_signal(self):
        before = self.measure("2026-11-23T14:29:59+00:00")  # 09:29:59 in New York
        during = self.measure("2026-11-23T14:30:01+00:00")
        weekend = self.measure("2026-11-21T12:00:00+00:00")
        self.assertEqual([row["reference_date"] for row in (before, during, weekend)], ["2026-11-23", "2026-11-24", "2026-11-23"])

    def test_horizon_counts_sessions_across_a_holiday(self):
        result = self.measure("2026-11-23T12:00:00+00:00")
        self.assertEqual((result["outcome_date"], result["status"]), ("2026-11-30", "measured"))
        self.assertAlmostEqual(result["return_fraction"], 115 / 101 - 1)

    def test_signal_stays_pending_until_the_last_session_is_complete(self):
        self.assertIsNone(self.measure("2026-11-25T18:00:00+00:00"))

    def test_missing_ticker_prices_are_not_losses(self):
        for day in (date(2026, 11, 23), date(2026, 11, 30)):
            result = self.measure("2026-11-23T12:00:00+00:00", {key: bar for key, bar in self.bars.items() if key != day})
            self.assertEqual((result["status"], result["return_fraction"]), ("missing_price", None))

    def test_daily_closes_start_on_the_signal_day_and_keep_missing_sessions(self):
        bars = {key: bar for key, bar in self.bars.items() if key != date(2026, 11, 25)}
        # 01:00 UTC on the 24th is still the 23rd in New York.
        self.assertEqual(self.measure("2026-11-24T01:00:00+00:00", bars, horizon=3)["session_prices"], [
            {"date": "2026-11-23", "close": 111}, {"date": "2026-11-24", "close": 112},
            {"date": "2026-11-25", "close": None}, {"date": "2026-11-27", "close": 114}])

    def run_batch(self, bars, attempts=0):
        query = self.db.table.return_value.select.return_value.eq.return_value.lte.return_value.order.return_value
        query.order.return_value.limit.return_value.execute.return_value.data = [
            {"signal_id": "s", "available_at": "2026-11-23T12:00:00+00:00", "horizon_sessions": 5, "attempts": attempts,
             "signal": {"ticker": "AAA"}}]
        calendar = [{"t": f"{day}T05:00:00Z", "o": 1, "c": 1} for day in SESSIONS]
        with patch.object(self.module, "fetch_daily_bars", return_value={"SPY": calendar, "AAA": bars}) as fetch:
            self.module.measure_batch(datetime(2026, 12, 3, 15, tzinfo=timezone.utc))
        self.assertLess(fetch.call_args.args[2], datetime(2026, 12, 3, 5, tzinfo=timezone.utc), "today is unfinished")
        return self.db.table.return_value.update.call_args.args[0]

    def test_missing_prices_are_retried_before_they_are_final(self):
        first = self.run_batch([])
        self.assertEqual((first["attempts"], "status" in first), (1, False))
        self.assertEqual(self.run_batch([], attempts=2)["status"], "missing_price")

    def test_mature_signal_is_stored(self):
        bars = [{"t": f"{day}T05:00:00Z", "o": 100, "c": 102} for day in SESSIONS]
        saved = self.run_batch(bars)
        self.assertEqual(saved["status"], "measured")
        self.assertAlmostEqual(saved["return_fraction"], .02)

    def test_unknown_symbol_does_not_block_the_others(self):
        def fetch(symbols, *_args, **_kwargs):
            if "BAD" in symbols:
                raise httpx.HTTPStatusError("bad", request=MagicMock(), response=SimpleNamespace(status_code=400))
            return {symbol: [{"t": "2026-11-23T05:00:00Z", "o": 1, "c": 1}] for symbol in symbols}

        now = datetime(2026, 12, 3, tzinfo=timezone.utc)
        with patch.object(self.module, "fetch_daily_bars", side_effect=fetch):
            bars = self.module.bars_by_day(["AAA", "BAD", "CCC"], now - timedelta(days=9), now)
        self.assertEqual(set(bars), {"AAA", "CCC", "SPY"})


if __name__ == "__main__":
    unittest.main()
