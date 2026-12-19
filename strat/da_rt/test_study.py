import numpy as np
import pandas as pd

from strat.da_rt.study import features, pnl_rows


def test_forecast_cannot_read_recent_or_future_spreads():
    days = pd.date_range("2022-01-01", periods=60)
    source = pd.DataFrame({"delivery_date": days.strftime("%Y-%m-%d"), "date": days,
                           "block": "00-05", "spread": np.arange(60, dtype=float),
                           "settled_spread": np.arange(60, dtype=float)})
    original = features(source).loc[40, ["rolling_28", "weekday_4", "reversal_4", "blend"]]
    changed = source.copy()
    changed.loc[37:, "spread"] = 10000.0  # D-3 and later are unavailable at bid time
    revised = features(changed).loc[40, original.index]
    pd.testing.assert_series_equal(original, revised)
    changed.loc[36, "spread"] = -10000.0  # D-4 is allowed
    assert features(changed).loc[40, "reversal_4"] != original["reversal_4"]


def test_inc_dec_settlement_sign_and_cost():
    day = pd.Timestamp("2023-06-01")
    frame = pd.DataFrame({"delivery_date": ["2023-06-01"], "date": [day],
                          "block": ["00-05"], "spread": [10.0], "settled_spread": [10.0],
                          "rolling_28": [10.0], "weekday_4": [10.0],
                          "reversal_4": [-10.0], "blend": [10.0]})
    trades = pnl_rows(frame, cost=2.0).set_index("rule")
    assert trades.loc["always_dec", "net_usd_per_mw"] == 48.0
    assert trades.loc["always_inc", "net_usd_per_mw"] == -72.0
    assert trades.loc["rolling_28", "net_usd_per_mw"] == 48.0


if __name__ == "__main__":
    test_forecast_cannot_read_recent_or_future_spreads()
    test_inc_dec_settlement_sign_and_cost()
    print("2 checks passed")
