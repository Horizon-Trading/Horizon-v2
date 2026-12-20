import unittest

from src.metrics import max_drawdown, trade_metrics, trade_totals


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

    def test_drawdown(self):
        self.assertEqual(max_drawdown([100, 120, 90]), .25)
        self.assertEqual(max_drawdown([100, 110]), 0)
        self.assertIsNone(max_drawdown([]))


if __name__ == "__main__":
    unittest.main()
