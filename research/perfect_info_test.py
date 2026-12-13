"""Perfect-information test: if we KNEW a PJM reactor had tripped, how much would
that tell us about the real-time price and the real-time minus day-ahead spread?

This is the baseline the whole strategy rests on. If perfect knowledge of a trip
barely moves prices, then predicting trips can't create alpha.

Three questions:
  1. Effect size: after controlling for weather, load and seasonality, how much
     higher are RT prices / spreads while a reactor is tripped?
  2. Confounding: do trips happen on unusually hot/cold/high-load days?
  3. Forecasting: trained on 2018-2022, does adding a perfect "trip happened"
     flag improve out-of-sample 2023 spread forecasts?

Timing matters. PJM's day-ahead (DA) market clears the day before delivery, so:
  - "same day" hours (trip onset -> end of that delivery day): DA prices could
    NOT know about the trip. This is where a spread signal should live.
  - "next day" hours (the following delivery day): DA cleared after the trip, so
    DA should already reflect it. The spread effect should shrink toward zero.

Inputs are the committed curated panels (hourly PJM-RTO prices, metered load,
regional weather) and the reviewed NRC event ledger. Run from repo root:

    python3 research/perfect_info_test.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data/curated/pilot"
SPLITS = {"development": "development-backfill-final", "validation": "validation-backfill-final"}
OUT = ROOT / "reports/perfect_info"
ELLIOTT = ("2022-12-23", "2022-12-26")  # Winter Storm Elliott: grid emergency, inclusive


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    panels, events = [], []
    for name, folder in SPLITS.items():
        panel = pd.read_csv(PILOT / folder / "panel.csv", parse_dates=["interval_start_utc"])
        panels.append(panel)
        ev = pd.read_csv(PILOT / folder / "events.csv")
        events.append(ev)
    panel = pd.concat(panels, ignore_index=True)
    panel = panel.rename(columns={"archive_spread": "spread_rt_da", "da_archive_lmp": "da"})
    panel["rt"] = panel["rt_lmp"]
    panel = panel[["interval_start_utc", "delivery_date", "split", "local_hour", "day_of_week",
                   "month", "da", "rt", "spread_rt_da", "load_mw", "temperature_c"]].copy()
    panel["year"] = panel.interval_start_utc.dt.year
    panel["load_gw"] = panel.load_mw / 1000
    panel["elliott"] = panel.delivery_date.between(*ELLIOTT)

    ev = pd.concat(events, ignore_index=True)
    # Unplanned, inside PJM, known onset time, at-power (lost MW estimated).
    ev = ev[(ev.scope == "pjm") & (ev.classification == "unplanned") & (ev.known_in_advance == "no")
            & ev.onset_utc.notna() & ev.estimated_lost_mw.notna()].copy()
    ev["onset_utc"] = pd.to_datetime(ev.onset_utc, utc=True)
    return panel, ev


def tag_trip_hours(panel: pd.DataFrame, ev: pd.DataFrame) -> pd.DataFrame:
    """Mark hours where an unplanned trip is 'active' and DA could / couldn't know."""
    panel = panel.copy()
    panel["same_day"] = 0          # onset hour -> end of the trip's delivery day
    panel["next_day"] = 0          # the following delivery day
    panel["lost_gw_same_day"] = 0.0
    panel["first_3h"] = 0          # hour containing the trip + next 2 hours
    panel["hours_since_onset"] = np.nan
    for e in ev.itertuples():
        start = e.onset_utc.ceil("h")
        day = e.event_date
        next_day = (pd.Timestamp(day) + pd.Timedelta(days=1)).date().isoformat()
        same = (panel.interval_start_utc >= start) & (panel.delivery_date == day)
        nxt = panel.delivery_date == next_day
        panel.loc[same, "same_day"] = 1
        panel.loc[same, "lost_gw_same_day"] += e.estimated_lost_mw / 1000
        panel.loc[nxt, "next_day"] = 1
        trip_hour = e.onset_utc.floor("h")  # hour 0 = the hour the trip happened in
        early = (panel.interval_start_utc >= trip_hour) & (panel.interval_start_utc < trip_hour + pd.Timedelta(hours=3))
        panel.loc[early, "first_3h"] = 1
        window = (panel.interval_start_utc >= trip_hour - pd.Timedelta(hours=12)) & \
                 (panel.interval_start_utc < trip_hour + pd.Timedelta(hours=36))
        h = (panel.loc[window, "interval_start_utc"] - trip_hour) / pd.Timedelta(hours=1)
        panel.loc[window, "hours_since_onset"] = panel.loc[window, "hours_since_onset"].fillna(h)
    return panel


# Controls for the confounder concern: weather and realized demand, plus seasonality.
CONTROLS = "load_gw + I(load_gw**2) + temperature_c + I(temperature_c**2) + C(month):C(local_hour) + C(day_of_week) + C(year)"


def regress(df: pd.DataFrame, y: str, treat: str) -> dict:
    model = smf.ols(f"{y} ~ {treat} + {CONTROLS}", data=df).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(df.delivery_date)[0]})
    out = {}
    for t in treat.split(" + "):
        lo, hi = model.conf_int().loc[t]
        out[t] = {"coef": model.params[t], "ci95": [lo, hi], "p": model.pvalues[t]}
    return out


def effect_size(panel: pd.DataFrame) -> dict:
    """Q1: average price effect while a trip is active, controlling for confounders."""
    samples = {
        "all hours": panel,
        "excluding Winter Storm Elliott": panel[~panel.elliott],
    }
    results = {}
    for label, df in samples.items():
        results[label] = {}
        for y in ("rt", "spread_rt_da"):
            results[label][y] = regress(df, y, "same_day + next_day")
        results[label]["spread_per_lost_gw"] = regress(df, "spread_rt_da", "lost_gw_same_day")
        results[label]["spread_first_3h"] = regress(df, "spread_rt_da", "first_3h")
    # Without weather/load controls, to see how much the controls matter.
    df = panel[~panel.elliott]
    naive = smf.ols("spread_rt_da ~ same_day + next_day + C(month):C(local_hour) + C(year)", data=df).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(df.delivery_date)[0]})
    results["no weather/load controls (excl. Elliott)"] = {
        "spread_rt_da": {"same_day": {"coef": naive.params["same_day"],
                                      "ci95": list(naive.conf_int().loc["same_day"]),
                                      "p": naive.pvalues["same_day"]}}}
    return results


def confounding(panel: pd.DataFrame, ev: pd.DataFrame) -> dict:
    """Q2: are trips more likely on extreme-weather / high-load days?"""
    df = panel.copy()
    grp = df.groupby(["month", "local_hour"])
    for col in ("temperature_c", "load_gw"):
        df[f"{col}_z"] = (df[col] - grp[col].transform("mean")) / grp[col].transform("std")
    df["temp_extreme"] = df.temperature_c_z.abs()
    at_onset = df[df.hours_since_onset.between(-6, -1)]  # the 6 hours BEFORE each trip
    return {
        "pre_trip_mean_load_z": at_onset.load_gw_z.mean(),
        "pre_trip_mean_abs_temp_z": at_onset.temp_extreme.mean(),
        "all_hours_mean_abs_temp_z": df.temp_extreme.mean(),
        # Under no confounding this is ~10% (z > 1.28 is the top decile of a normal).
        "share_pre_trip_hours_load_z_above_1.28": float((at_onset.load_gw_z > 1.28).mean()),
        "share_all_hours_load_z_above_1.28": float((df.load_gw_z > 1.28).mean()),
        "trips_by_season": ev.assign(m=pd.to_datetime(ev.event_date).dt.month)
                             .m.map(lambda m: "winter" if m in (12, 1, 2) else "summer" if m in (6, 7, 8) else "shoulder")
                             .value_counts().to_dict(),
    }


def forecast(panel: pd.DataFrame) -> dict:
    """Q3: train on 2018-2022, test on 2023. Does a perfect trip flag reduce error?"""
    train = panel[(panel.split == "development") & ~panel.elliott]
    test = panel[panel.split == "validation"].copy()
    base = f"spread_rt_da ~ da + {CONTROLS.replace(' + C(year)', '')}"
    oracle = base + " + same_day + next_day"
    out = {}
    for name, formula in (("baseline", base), ("baseline + perfect trip flag", oracle)):
        m = smf.ols(formula, data=train).fit()
        test[name] = m.predict(test)
    trip = test.same_day == 1
    for name in ("baseline", "baseline + perfect trip flag"):
        err = (test.spread_rt_da - test[name]).abs()
        out[name] = {"mae_all_hours": err.mean(), "mae_trip_hours": err[trip].mean()}
    out["zero forecast (spread = 0)"] = {"mae_all_hours": test.spread_rt_da.abs().mean(),
                                         "mae_trip_hours": test.spread_rt_da[trip].abs().mean()}
    out["test_trip_hours"] = int(trip.sum())
    out["test_trip_days"] = int(test.loc[trip, "delivery_date"].nunique())
    return out


def oracle_trade(panel: pd.DataFrame) -> dict:
    """If you knew every trip instantly, and 'bought DA / sold RT' (profit = RT - DA)
    for every remaining hour of that delivery day, what would you earn per MWh?
    Upper bound: no costs, no information delay, DA bids are actually placed a day earlier.
    """
    df = panel[panel.same_day == 1]
    daily = df.groupby("delivery_date").spread_rt_da.mean()
    no_elliott = daily.drop([d for d in daily.index if ELLIOTT[0] <= d <= ELLIOTT[1]], errors="ignore")
    def stats(s):
        boot = [s.sample(len(s), replace=True, random_state=i).mean() for i in range(2000)]
        return {"trip_days": len(s), "mean_$per_mwh": s.mean(), "median": s.median(),
                "win_rate": float((s > 0).mean()), "boot_ci95": list(np.percentile(boot, [2.5, 97.5]))}
    return {"all": stats(daily), "excluding Elliott": stats(no_elliott)}


def strategy_grid(panel: pd.DataFrame, ev: pd.DataFrame) -> pd.DataFrame:
    """Try simple trade variants: long RT - DA, entering `lag` hours after the hour
    the trip happened in, holding for `hold` hours. P&L per trip = average raw
    spread over the held hours ($/MWh). Also filters: bigger trips, high-demand days.

    Still optimistic: perfect trip timing, no costs, and in practice a DA position
    has to be placed the day before, so same-day entries are not executable as
    PJM virtual bids. If these don't work, a realistic version won't either.
    """
    s = panel.set_index("interval_start_utc")
    spread = s.spread_rt_da
    grp = panel.groupby(["month", "local_hour"]).load_gw
    load_z = pd.Series(((panel.load_gw - grp.transform("mean")) / grp.transform("std")).values,
                       index=panel.interval_start_utc)
    trips = ev.copy()
    trips["trip_hour"] = trips.onset_utc.dt.floor("h")
    trips["elliott"] = trips.event_date.between(*ELLIOTT)
    trips["pre_load_z"] = [load_z.reindex(pd.date_range(end=t - pd.Timedelta(hours=1), periods=6, freq="h")).mean()
                           for t in trips.trip_hour]
    big = trips.estimated_lost_mw > trips.estimated_lost_mw.median()
    filters = {"all trips": ~trips.elliott,
               "bigger trips (above median MW)": ~trips.elliott & big,
               "high-demand days (load above normal)": ~trips.elliott & (trips.pre_load_z > 0),
               "all trips incl. Elliott": trips.elliott | ~trips.elliott}
    rows = []
    for fname, mask in filters.items():
        for lag in (0, 1, 2, 4, 8):
            for hold in (3, 6, 24):
                pnl = []
                for t in trips.loc[mask, "trip_hour"]:
                    hours = pd.date_range(t + pd.Timedelta(hours=lag), periods=hold, freq="h")
                    vals = spread.reindex(hours)
                    if vals.notna().all():
                        pnl.append(vals.mean())
                pnl = pd.Series(pnl)
                boot = [pnl.sample(len(pnl), replace=True, random_state=i).mean() for i in range(1000)]
                lo, hi = np.percentile(boot, [2.5, 97.5])
                rows.append({"filter": fname, "entry_lag_h": lag, "hold_h": hold, "trips": len(pnl),
                             "mean_pnl": pnl.mean(), "median_pnl": pnl.median(),
                             "win_rate": (pnl > 0).mean(), "ci_low": lo, "ci_high": hi,
                             "ci_excludes_zero": bool(lo > 0 or hi < 0)})
    return pd.DataFrame(rows)


def event_profile(panel: pd.DataFrame) -> None:
    """Chart: average spread by hours since trip onset, vs. typical spread for that hour/month."""
    df = panel[~panel.elliott].copy()
    df["normal"] = df.groupby(["month", "local_hour"]).spread_rt_da.transform("median")
    df["excess"] = df.spread_rt_da - df.normal
    prof = df.dropna(subset=["hours_since_onset"]).groupby("hours_since_onset").excess
    mean, n = prof.mean(), prof.size()
    se = prof.std() / np.sqrt(n)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.axhline(0, color="#999", lw=1)
    ax.axvline(0, color="#c0392b", lw=1, ls="--")
    ax.fill_between(mean.index, mean - 1.96 * se, mean + 1.96 * se, color="#2c7fb8", alpha=0.2)
    ax.plot(mean.index, mean.values, color="#2c7fb8", lw=2)
    ax.set_xlabel("Hours since reactor trip (0 = hour the trip happened in)")
    ax.set_ylabel("RT − DA spread vs. normal ($/MWh)")
    ax.set_title("Spread around unplanned PJM reactor trips (excl. Winter Storm Elliott)")
    fig.tight_layout()
    fig.savefig(OUT / "spread_around_trips.png", dpi=150)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    panel, ev = load()
    panel = tag_trip_hours(panel, ev)
    results = {
        "events": {"n_unplanned_pjm_trips": len(ev),
                   "median_lost_mw": float(ev.estimated_lost_mw.median()),
                   "by_split": ev.event_id.str[:4].astype(int).lt(2023).map({True: "2018-2022", False: "2023"}).value_counts().to_dict()},
        "effect_size": effect_size(panel),
        "confounding": confounding(panel, ev),
        "forecast_2023": forecast(panel),
        "oracle_trade": oracle_trade(panel),
        "context": {"mean_abs_spread_all_hours": panel.spread_rt_da.abs().mean(),
                    "median_abs_spread_all_hours": panel.spread_rt_da.abs().median(),
                    "pjm_mean_load_gw": panel.load_gw.mean()},
    }
    event_profile(panel)
    grid = strategy_grid(panel, ev)
    grid.round(3).to_csv(OUT / "strategies.csv", index=False)
    results["strategies"] = {"variants_tested": len(grid),
                             "ci_excludes_zero": grid[grid.ci_excludes_zero].round(3).to_dict("records")}
    (OUT / "results.json").write_text(json.dumps(results, indent=2, default=float))
    print(json.dumps(results, indent=2, default=lambda x: round(float(x), 3)))


if __name__ == "__main__":
    main()
