"""Sensitivity of the trip response to how late a trader learns of the trip.

The published study measures the six full hours after physical onset. A trader
only acts once the trip is public, so this script delays the start of the
"after" window by LAG hours (the six-hour pre-trip baseline is unchanged) and
re-scores every trip with the repo's own estimator. It also splits trips by
pre-trip load, since a hot/cold-driven demand surge is a confounder.

    python research/lag_strategy.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research import pjm_trip_response as ptr  # noqa: E402

RNG = np.random.default_rng(20261212)
LAGS = [0, 1, 2, 3, 6, 12]
B = 20000
DIRS = {"development": ROOT / "data/curated/pilot/development-backfill-final",
        "validation": ROOT / "data/curated/pilot/validation-backfill-final"}


def load(period):
    folder = DIRS[period]
    panel = pd.read_csv(folder / "panel.csv", index_col="interval_start_utc", parse_dates=["interval_start_utc"])
    ledger = pd.read_csv(folder / "events.csv", parse_dates=["onset_utc"])
    ledger["onset_utc"] = pd.to_datetime(ledger.onset_utc, utc=True)
    return panel, ledger


def run(lag, data):
    base = ptr.window

    def delayed(onset):
        before = pd.date_range(end=onset.floor("h") - pd.Timedelta(hours=1), periods=6, freq="h")
        after = pd.date_range(start=onset.ceil("h") + pd.Timedelta(hours=lag), periods=6, freq="h")
        return before.append(after)

    ptr.window = delayed
    try:
        rows = []
        for period, (panel, ledger) in data.items():
            res = ptr.measure(panel, ledger, ptr.PRICES["archive"])
            for r in res["events"]:
                r["period"] = period
                rows.append(r)
    finally:
        ptr.window = base
    return pd.DataFrame(rows)


def summarize(x):
    x = np.asarray(x, float)
    n = len(x)
    flips = RNG.choice([-1, 1], size=(B, n))
    p = float((np.abs((flips * x).mean(1)) >= abs(x.mean()) - 1e-12).mean())
    boots = RNG.choice(x, size=(B, n)).mean(1)
    return {"n": n, "mean": x.mean(), "median": float(np.median(x)), "positive": int((x > 0).sum()),
            "perm_p": p, "boot_ci95": np.percentile(boots, [2.5, 97.5]).tolist(),
            "wilcoxon_p": float(stats.wilcoxon(x).pvalue)}


def main():
    data = {p: load(p) for p in DIRS}
    out = {"lags": {}, "load_split": {}}
    for lag in LAGS:
        df = run(lag, data)
        df = df.drop(df.adjusted_spread.idxmax()) if lag == 0 else df
        # drop Elliott at every lag by event id, found at lag 0
        if lag == 0:
            elliott = run(0, data).sort_values("adjusted_spread").event.iloc[-1]
        df = df[df.event != elliott]
        out["lags"][lag] = {"spread": summarize(df.adjusted_spread), "rt": summarize(df.adjusted_rt)}
    # Load split at lag 0: pre-trip load at or above/below the median trip
    df0 = run(0, data)
    df0 = df0[df0.event != elliott]
    loads = {}
    for period, (panel, ledger) in data.items():
        for ev in ledger.loc[ledger.eligible].itertuples():
            hrs = ptr.window(ev.onset_utc)[:6]
            loads[ev.event_id] = panel.reindex(hrs).load_mw.mean()
    df0["pre_load"] = df0.event.map(loads)
    df0 = df0.dropna(subset=["pre_load"])
    hi = df0.pre_load >= df0.pre_load.median()
    out["load_split"] = {"median_load_mw": float(df0.pre_load.median()),
                         "high_load": summarize(df0[hi].adjusted_spread),
                         "low_load": summarize(df0[~hi].adjusted_spread)}
    out["elliott"] = elliott
    (ROOT / "reports/lag_strategy.json").write_text(json.dumps(out, indent=2, default=float))
    print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
