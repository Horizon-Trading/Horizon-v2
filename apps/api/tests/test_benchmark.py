import unittest

from src.benchmark import align

# Thursday 3 December to Tuesday 8 December 2026, including the weekend.
POINTS = [{"date": f"2026-12-0{day}", "index": index} for day, index in ((3, 100), (4, 102), (5, 102), (6, 102), (7, 101), (8, 104))]


def prices(**closes):
    return [{"session_date": "2026-12-" + day[1:], "close": close} for day, close in closes.items()]


class AlignTests(unittest.TestCase):
    def test_weekend_and_missing_observation_are_not_compared(self):
        result = align(POINTS, prices(d03=500, d04=505, d08="510"))  # Monday's price is missing
        self.assertEqual([row["date"] for row in result["series"]], ["2026-12-03", "2026-12-04", "2026-12-08"])
        self.assertEqual([row["benchmark"] for row in result["series"]], [100, 101, 102])
        self.assertEqual((result["status"], result["missing_dates"]), ("partial", ["2026-12-07"]))
        self.assertEqual((result["matched_days"], result["expected_days"]), (3, 4))
        self.assertAlmostEqual(result["account_return"], .04)
        self.assertAlmostEqual(result["benchmark_return"], .02)

    def test_both_series_restart_at_the_first_shared_date(self):
        result = align(POINTS, prices(d02=490, d04=505, d07=515.1, d08=520))
        self.assertEqual((result["series"][0]["account"], result["series"][0]["benchmark"]), (100, 100))
        self.assertAlmostEqual(result["account_return"], 104 / 102 - 1, places=5)

    def test_full_coverage_and_account_gaps(self):
        full = prices(d03=1, d04=1, d07=1, d08=1)
        self.assertEqual(align(POINTS, full)["status"], "complete")
        gap = [{**point, "index": None} if point["date"] == "2026-12-04" else point for point in POINTS]
        self.assertEqual([row["date"] for row in align(gap, full)["series"]], ["2026-12-03", "2026-12-07", "2026-12-08"])

    def test_no_overlap_is_unavailable_rather_than_flat(self):
        for closes in ([], prices(d04=505)):
            result = align(POINTS, closes)
            self.assertEqual((result["status"], result["series"], result["benchmark_return"]), ("unavailable", [], None))


if __name__ == "__main__":
    unittest.main()
