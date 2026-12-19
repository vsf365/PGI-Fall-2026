"""Checks for the timing and cost conventions most likely to bias this study."""

import unittest

import pandas as pd

from .study import backtest, eligible_scores, target_weights


class MomentumTimingTests(unittest.TestCase):
    def test_twelve_one_skips_latest_month(self):
        periods = [str(p) for p in pd.period_range("2023-01", "2024-02", freq="M")]
        closes = pd.DataFrame(100.0, index=periods, columns=["A", "B"])
        closes.loc["2023-12", ["A", "B"]] = [200.0, 150.0]
        closes.loc["2024-01", ["A", "B"]] = [1.0, 300.0]
        opens = pd.DataFrame(100.0, index=periods, columns=["A", "B"])
        rule = {"name": "test", "lookback_months": 12, "skip_months": 1, "holdings": 1}
        scores = eligible_scores(periods, len(periods) - 1, rule, opens, closes, ["A", "B"])
        self.assertGreater(scores["A"], scores["B"])
        self.assertEqual(target_weights(periods, len(periods) - 1, rule, opens, closes, ["A", "B"]), {"A": 1.0})
        closes.loc["2024-02", "B"] = 100000.0
        self.assertEqual(target_weights(periods, len(periods) - 1, rule, opens, closes, ["A", "B"]), {"A": 1.0})

    def test_first_open_return_and_initial_one_way_cost(self):
        periods = ["2024-01", "2024-02", "2024-03"]
        opens = pd.DataFrame({"A": [100.0, 100.0, 110.0],
                              "SPY": [100.0, 100.0, 100.0],
                              "XLU": [100.0, 100.0, 100.0]}, index=periods)
        closes = opens.copy()
        config = {"development_first_month": "2024-02", "validation_first_month": "2024-03",
                  "validation_last_month": "2024-02"}
        result = backtest(config, periods, opens, closes, None, ["A"], 100)
        self.assertEqual(result.holdings.iloc[0], "A")
        self.assertAlmostEqual(result.gross_return.iloc[0], 0.10)
        self.assertAlmostEqual(result.cost_fraction.iloc[0], 0.01)
        self.assertAlmostEqual(result.net_return.iloc[0], 1.10 * 0.99 - 1)


if __name__ == "__main__":
    unittest.main()
