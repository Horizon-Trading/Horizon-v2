import unittest

from src.equity import account_check, daily_equity


def day(date, cash, holdings=0.0, **changes):
    return {"trading_day": date, "cash": cash, "holdings": holdings, "equity": cash + (holdings or 0), "stale_marks": 0,
            "missing_marks": 0, **changes}


# Buy 10 at $100 on the 2nd, sell at $102 on the 3rd, with an assumed $1 per side.
TRADE = [day("2026-12-01", 1000), day("2026-12-02", 0, 1010), day("2026-12-03", 1020)]
FEES = [{"trading_day": "2026-12-02", "amount": 1}, {"trading_day": "2026-12-03", "amount": 1}]


class DailyEquityTests(unittest.TestCase):
    def test_closed_trade_ends_at_net_result(self):
        points = daily_equity(TRADE, [], FEES)
        self.assertEqual([point["equity"] for point in points], [1000, 1009, 1018])
        self.assertEqual([point["trading_pnl"] for point in points], [0, 9, 18])
        self.assertAlmostEqual(points[-1]["index"], 101.8)

    def test_deposit_and_withdrawal_are_not_profit(self):
        points = daily_equity([*TRADE, day("2026-12-04", 1520), day("2026-12-07", 1420)],
                              [{"occurred_on": "2026-12-04", "amount": "500"}, {"occurred_on": "2026-12-06", "amount": -100},
                               {"occurred_on": "2026-11-30", "amount": 1000}], FEES)
        self.assertEqual([point["equity"] for point in points[-2:]], [1518, 1418])
        self.assertEqual([point["trading_pnl"] for point in points[-2:]], [18, 18])
        self.assertAlmostEqual(points[-1]["index"], 101.8)

    def test_missing_price_leaves_a_gap_and_keeps_later_results(self):
        points = daily_equity([TRADE[0], day("2026-12-02", 0, None, missing_marks=1), TRADE[2]],
                              [{"occurred_on": "2026-12-02", "amount": 0.5}], FEES)
        self.assertIsNone(points[1]["equity"])
        self.assertIsNone(points[1]["index"])
        self.assertEqual(points[2]["trading_pnl"], 17.5)
        self.assertAlmostEqual(points[2]["index"], 101.75)

    def test_stale_prices_are_flagged(self):
        points = daily_equity([day("2026-12-01", 0, 1000, stale_marks=2)], [], [])
        self.assertTrue(points[0]["stale"])

    def test_older_snapshots_use_the_reported_total(self):
        points = daily_equity([{"trading_day": "2026-11-01", "cash": 5, "equity": 900}, TRADE[0]], [], [])
        self.assertEqual([(point["equity"], point["source"]) for point in points], [(900, "broker"), (1000, "calculated")])


class AccountCheckTests(unittest.TestCase):
    def test_difference_from_the_broker_is_shown(self):
        check = account_check(day("2026-12-01", 100, 50.25, equity=151))
        self.assertEqual((check["equity"], check["difference"]), (150.25, -0.75))
        self.assertIsNone(account_check(day("2026-12-01", 100, None, missing_marks=1))["equity"])
        self.assertIsNone(account_check({"cash": 1, "equity": 1}))
        self.assertIsNone(account_check(None))


if __name__ == "__main__":
    unittest.main()
