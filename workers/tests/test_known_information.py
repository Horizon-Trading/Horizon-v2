"""Scores may use only what was known when the signal was first created."""
import importlib
import sys
import unittest
from datetime import datetime, timedelta, timezone
from math import isclose
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

from market_data.features import calculate_features
from signals.scoring import score_signal

CAPTURED = datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc)
SCORED = "2026-12-01T15:00:02+00:00"


def model(returns, *_args):
    return {"expected_return": sum(returns), "probability_profit": min(max(0.5 + sum(returns), 0), 1)}


def bars(changes=None):
    """Forty daily closes of 100 up to the day after the capture day."""
    changes = changes or {}
    days = [CAPTURED.date() + timedelta(days=offset) for offset in range(-38, 2)]
    return [{"t": f"{day}T05:00:00Z", "c": changes.get((day - CAPTURED.date()).days, 100), "v": 1000} for day in days]


class PriceTests(unittest.TestCase):
    def score(self, changes=None):
        features = calculate_features(bars(changes), bars(), CAPTURED)
        snapshot = {"id": "s", "news_event_id": "e", "ticker": "AAA", "price": 100,
                    "captured_at": CAPTURED.isoformat(), **features}
        with patch("signals.scoring.run_quant", side_effect=model):
            return score_signal({"id": "e", "ticker": "AAA", "title": "AAA reports earnings"}, snapshot)

    def test_later_price_spike_leaves_the_score_unchanged(self):
        # The capture day itself is unfinished, so it counts as later too.
        self.assertEqual(self.score({0: 500, 1: 900}), self.score())

    def test_earlier_price_still_affects_the_score(self):
        self.assertGreater(self.score({-1: 110})["score"], self.score()["score"])

    def test_features_from_the_capture_day_are_rejected(self):
        snapshot = {"id": "s", "news_event_id": "e", "ticker": "AAA", "feature_data": {"as_of": "2026-12-01"}}
        event = {"id": "e", "ticker": "AAA", "title": "T"}
        for captured in ("2026-12-01T15:00:00+00:00", "2026-12-02T03:00:00+00:00"):  # both 1 December in New York
            with self.subTest(captured=captured), self.assertRaises(ValueError):
                score_signal(event, {**snapshot, "captured_at": captured})
        score_signal(event, {**snapshot, "captured_at": "2026-12-02T15:00:00+00:00"})


class HeadlineTests(unittest.TestCase):
    event = {"id": "e", "article_id": "a", "ticker": "AAA", "title": "Correction: AAA to be acquired",
             "event_type": "merger_acquisition"}

    def known(self, signals, revisions):
        """`revisions` are (replaced_at, title) pairs, oldest first."""
        repository = ModuleType("news.repository")
        db = repository.supabase = MagicMock()

        def table(name):
            query = MagicMock()
            for method in ("select", "eq", "order"):
                getattr(query, method).return_value = query
            rows = [{"created_at": at} for at in signals] if name == "signals" else []

            def later(_column, at):
                rows.extend({"title": title} for replaced_at, title in revisions if replaced_at > at)
                return query

            query.gt.side_effect = later
            query.limit.side_effect = lambda count: SimpleNamespace(execute=lambda: SimpleNamespace(data=rows[:count]))
            return query

        db.table.side_effect = table
        with patch.dict(sys.modules, {"news.repository": repository}):
            sys.modules.pop("signals.repository", None)
            module = importlib.import_module("signals.repository")
            sys.modules.pop("signals.repository", None)
        return module.as_first_scored(self.event)

    def test_later_correction_is_ignored_when_rescoring(self):
        known = self.known([SCORED], [("2026-12-01T16:00:00+00:00", "AAA reports a new office"),
                                      ("2026-12-01T17:00:00+00:00", "AAA in talks")])
        self.assertEqual((known["title"], known["event_type"]), ("AAA reports a new office", "other"))
        snapshot = {"id": "s", "news_event_id": "e", "ticker": "AAA", "price": 1}
        original = score_signal({"id": "e", "ticker": "AAA", "title": "AAA reports a new office"}, snapshot)
        self.assertEqual(score_signal(known, snapshot)["score"], original["score"])
        self.assertFalse(isclose(score_signal(self.event, snapshot)["score"], original["score"]))

    def test_correction_before_the_decision_is_used(self):
        self.assertEqual(self.known([SCORED], [("2026-12-01T15:00:01+00:00", "AAA reports a new office")]), self.event)

    def test_first_score_uses_the_current_text(self):
        self.assertEqual(self.known([], [("2026-12-01T16:00:00+00:00", "Old")]), self.event)


if __name__ == "__main__":
    unittest.main()
