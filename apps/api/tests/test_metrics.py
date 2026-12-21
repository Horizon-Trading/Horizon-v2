import unittest

from src.metrics import max_drawdown, signal_statistics, trade_metrics, trade_totals


def trades(*nets, fees_known=True):
    return [{"net_pnl": net, "realized_pnl": net + 2, "fees_known": fees_known} for net in nets]


class MetricTests(unittest.TestCase):
    def test_wins_losses_and_breakevens(self):
        result = trade_metrics(trade_totals(trades(20, -10, 0)))
        self.assertEqual((result["net_pnl"], result["profit_factor"], result["closed_trades"]), (10, 2, 3))
        self.assertAlmostEqual(result["win_rate"], 1 / 3)  # a breakeven counts as a trade, not a win

    def test_undefined_ratios_have_no_value(self):
        empty = trade_metrics(trade_totals([]))
        self.assertEqual([empty[key] for key in ("win_rate", "net_pnl", "gross_pnl", "profit_factor")], [None] * 4)
        self.assertIsNone(trade_metrics(trade_totals(trades(5, 0)))["profit_factor"])
        self.assertEqual(trade_metrics(trade_totals(trades(-5)))["profit_factor"], 0)

    def test_trades_without_recorded_fees_are_counted(self):
        self.assertEqual(trade_metrics(trade_totals(trades(1, 2, fees_known=False)))["trades_without_fees"], 2)

    def test_signal_counts_cover_everyone_and_skip_unknown_results(self):
        def group(status, direction, traded, signals, gains=0, total=None):
            return {"status": status, "direction": direction, "traded": traded, "signals": signals, "gains": gains, "return_sum": total}

        groups = [group("measured", "long", True, 1, 1, .04), group("measured", "long", False, 3, 1, -.02),
                  group("measured", "watch", False, 2, 0, -.02), group("pending", "long", False, 5),
                  group("missing_price", "long", False, 4)]
        result = signal_statistics(groups)
        self.assertEqual(result["total"], result["measured"] + result["pending"] + result["missing_price"])
        self.assertEqual((result["total"], result["traded"], result["not_traded"]), (15, 1, 14))
        self.assertEqual((result["long"]["measured"], result["long"]["gain_rate"]), (4, .5))
        self.assertAlmostEqual(result["long"]["average_return"], .005)
        self.assertAlmostEqual(result["watch"]["average_return"], -.01)
        self.assertIsNone(signal_statistics([])["long"]["gain_rate"])

    def test_drawdown(self):
        self.assertEqual(max_drawdown([100, 120, 90]), .25)
        self.assertEqual(max_drawdown([100, 110]), 0)
        self.assertIsNone(max_drawdown([]))


if __name__ == "__main__":
    unittest.main()
