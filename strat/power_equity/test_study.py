"""Small clock and accounting checks; run with python -m strat.power_equity.test_study."""

import numpy as np
import pandas as pd

from strat.power_equity.study import backtest, signal


def test_signal_uses_delivery_day_price_and_prior_baseline():
    # The D day-ahead quote is assumed to have been posted on D-1; it may be
    # used for the D open. The comparator baseline excludes D itself.
    days = pd.date_range("2023-01-01", periods=3)
    frame = pd.DataFrame({"da_peak": [50., 80., 30.], "baseline": [40., 40., 40.],
                          "surprise": [10., 40., -10.], "PEG_r1": [0., .02, 0.],
                          "XLU_r1": [0., .01, 0.], "SPY_r1": [0., 0., 0.]}, index=days)
    assert signal(frame, "high_surprise_15").tolist() == [False, True, False]
    result = backtest(frame, "high_surprise_15", fee_bps=10)
    assert result.asset.tolist() == ["XLU", "PEG", "XLU"]
    assert result.traded_notional.tolist() == [1, 2, 2]
    assert np.isclose(result.net_return.iloc[1], (1 - .002) * 1.02 - 1)


if __name__ == "__main__":
    test_signal_uses_delivery_day_price_and_prior_baseline()
    print("1 check passed")
