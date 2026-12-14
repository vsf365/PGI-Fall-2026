"""Derive a derating signal from hourly regional nuclear output and test price response.

Detector: a sudden, sustained step down in a region's hourly nuclear generation
(EIA-930), not a slow planned ramp and not a one-hour data glitch.
Validation: how many of the NRC-documented PJM trips does it find, and how big
is the drop it sees? Response: the PJM study's estimator, unchanged, applied to
every detected event.

    python research/derating_collect.py     # first, downloads the EIA data
    python research/derating_signal.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research import pjm_trip_response as ptr  # noqa: E402
from research.signal_stats import describe  # noqa: E402

DATA = ROOT / "data/curated/derating/nuclear_hourly.csv"
THRESHOLDS = [500, 800, 1000]   # MW; roughly half a reactor, most of one, a full one
SUDDEN = 0.7                    # share of the drop that must occur within two hours
MERGE_HOURS = 6                 # detections this close are one event
PJM_PANELS = {"development": ROOT / "data/curated/pilot/development-backfill-final",
              "validation": ROOT / "data/curated/pilot/validation-backfill-final"}


def series(ba):
    d = pd.read_csv(DATA, parse_dates=["interval_start_utc"])
    x = d[d.ba == ba].set_index("interval_start_utc").nuclear_mw
    x = x.reindex(pd.date_range(x.index.min(), x.index.max(), freq="h"))
    # drop one-to-few-hour spikes far from the surrounding level (reporting glitches)
    rm = x.rolling(25, center=True, min_periods=10).median()
    scale = 2500 if ba == "PJM" else 1500
    return x.mask((x - rm).abs() > scale)


def detect(x, threshold):
    """Sudden, sustained steps down. Returns one row per event."""
    before = x.shift(1).rolling(5, min_periods=4).median()            # median of t-5..t-1
    after = x.shift(-4).rolling(4, min_periods=3).median()             # median of t+1..t+4
    drop = before - after
    two_hour = x.shift(1) - x.shift(-1)                               # change across hour t
    hit = (drop >= threshold) & (two_hour >= SUDDEN * drop)
    rows = []
    for t in x.index[hit.fillna(False)]:
        rows.append({"onset_hour": t, "drop_mw": float(drop[t]), "step_mw": float(two_hour[t])})
    out = []
    for r in rows:  # merge detections of the same event: keep the biggest step
        if out and (r["onset_hour"] - out[-1]["onset_hour"]) <= pd.Timedelta(hours=MERGE_HOURS):
            if r["step_mw"] > out[-1]["step_mw"]:
                out[-1] = r
        else:
            out.append(r)
    return pd.DataFrame(out)


def nrc_trips():
    rows = []
    for period, folder in PJM_PANELS.items():
        e = pd.read_csv(folder / "events.csv", parse_dates=["onset_utc"])
        e["onset_utc"] = pd.to_datetime(e.onset_utc, utc=True)
        e["period"] = period
        rows.append(e)
    return pd.concat(rows, ignore_index=True)


def validate(events, ledger, x):
    trips = ledger[ledger.eligible]
    found = []
    for t in trips.itertuples():
        hour = t.onset_utc.floor("h")
        near = events[(events.onset_hour >= hour - pd.Timedelta(hours=2)) & (events.onset_hour <= hour + pd.Timedelta(hours=1))]
        step = float(x.get(hour - pd.Timedelta(hours=1), np.nan) - x.get(hour + pd.Timedelta(hours=1), np.nan))
        found.append({"event_id": t.event_id, "onset_utc": str(t.onset_utc), "detected": len(near) > 0,
                      "step_mw": step, "reactor": t.reactor})
    return pd.DataFrame(found)


def ledger_for(events, nrc, matched_ids):
    """Detected events as eligible; known NRC candidates that are not the same event block controls."""
    rows = [{"event_id": f"D{i}", "onset_utc": r.onset_hour + pd.Timedelta(minutes=30), "eligible": True, "exclusion": "",
             "event_date": (r.onset_hour - pd.Timedelta(hours=5)).date()} for i, r in enumerate(events.itertuples())]
    relevant = nrc[~nrc.exclusion.isin(["outside_pjm", "nrc_retracted", "not_a_trip"]) & ~nrc.event_id.isin(matched_ids)]
    for r in relevant.itertuples():
        rows.append({"event_id": r.event_id, "onset_utc": pd.NaT, "eligible": False,
                     "exclusion": r.exclusion if isinstance(r.exclusion, str) and r.exclusion else "other",
                     "event_date": pd.to_datetime(r.event_date).date()})
    L = pd.DataFrame(rows)
    L["onset_utc"] = pd.to_datetime(L.onset_utc, utc=True)
    return L


def main():
    x = series("PJM")
    nrc = nrc_trips()
    out = {"thresholds": {}}
    panels = {p: pd.read_csv(f / "panel.csv", index_col="interval_start_utc", parse_dates=["interval_start_utc"])
              for p, f in PJM_PANELS.items()}
    span = {"development": ("2018-07-01", "2023-01-01"), "validation": ("2023-01-01", "2024-01-01")}
    storm = (pd.Timestamp("2022-12-21", tz="UTC"), pd.Timestamp("2022-12-27", tz="UTC"))
    for thr in THRESHOLDS:
        ev = detect(x, thr)
        ev = ev[(ev.onset_hour >= "2018-07-08") & (ev.onset_hour < "2024-01-01")].reset_index(drop=True)
        v = validate(ev, nrc, x)
        v_in = v[pd.to_datetime(v.onset_utc) >= "2018-07-08"]
        matched = set()
        for t in nrc[nrc.eligible].itertuples():
            h = t.onset_utc.floor("h")
            if ((ev.onset_hour >= h - pd.Timedelta(hours=2)) & (ev.onset_hour <= h + pd.Timedelta(hours=1))).any():
                matched.add(t.event_id)
        ev["nrc_trip"] = [any(abs((r.onset_hour - nrc.loc[nrc.event_id == m, "onset_utc"].iloc[0].floor("h")).total_seconds()) <= 7200
                              for m in matched) for r in ev.itertuples()]
        ev["midnight"] = ev.onset_hour.dt.tz_convert("America/New_York").dt.hour == 0
        pre = [x[r.onset_hour - pd.Timedelta(hours=6): r.onset_hour - pd.Timedelta(hours=1)].median() for r in ev.itertuples()]
        ev["recovers_72h"] = [bool((x[r.onset_hour + pd.Timedelta(hours=2): r.onset_hour + pd.Timedelta(hours=72)] >= p - 250).any())
                              for r, p in zip(ev.itertuples(), pre)]
        L = ledger_for(ev, nrc, matched)
        res = []
        for period, pan in panels.items():
            lo, hi = map(pd.Timestamp, span[period])
            Lp = L[(L.onset_utc.isna()) | ((L.onset_utc >= lo.tz_localize("UTC")) & (L.onset_utc < hi.tz_localize("UTC")))]
            r = ptr.measure(pan, Lp, ptr.PRICES["archive"])
            for e in r["events"]:
                e["period"] = period
            res += r["events"]
        df = pd.DataFrame(res)
        idx = df.event.str[1:].astype(int)
        df["onset_hour"] = pd.to_datetime(list(ev.onset_hour.iloc[idx]), utc=True)
        df["drop_mw"] = ev.drop_mw.iloc[idx].to_numpy()
        df["nrc_trip"] = ev.nrc_trip.iloc[idx].to_numpy()
        df["midnight"] = ev.midnight.iloc[idx].to_numpy()
        df["recovers_72h"] = ev.recovers_72h.iloc[idx].to_numpy()
        df["storm"] = (df.onset_hour >= storm[0]) & (df.onset_hour < storm[1])
        main_ = df[~df.storm]
        subsets = {"all_ex_storm": main_,
                   "ex_midnight": main_[~main_.midnight | main_.nrc_trip],
                   "nrc_trips": main_[main_.nrc_trip],
                   "derates_non_midnight": main_[~main_.nrc_trip & ~main_.midnight],
                   "derates_non_midnight_recover_72h": main_[~main_.nrc_trip & ~main_.midnight & main_.recovers_72h]}
        entry = {"detected": int(len(ev)), "per_year": round(len(ev) / 5.5, 1), "measured": int(len(df)),
                 "midnight_detected": int(ev.midnight.sum()), "midnight_nrc_matched": int((ev.midnight & ev.nrc_trip).sum()),
                 "nrc_trips_in_span": int(len(v_in)), "nrc_trips_found": int(v_in.detected.sum()),
                 "median_step_trips_found": float(v_in[v_in.detected].step_mw.median()), "storm_events": int(df.storm.sum())}
        for name, sub in subsets.items():
            entry[name] = {"spread": describe(sub.adjusted_spread, name), "rt": describe(sub.adjusted_rt, name)} if len(sub) > 5 else {"n": int(len(sub))}
        wl = subsets["ex_midnight"].weather_load_spread.dropna()
        if len(wl) > 5:
            entry["ex_midnight_weather_load"] = describe(wl, "wl")
        main_ = subsets["ex_midnight"]
        # does a bigger drop mean a bigger move?  Spearman on |drop|
        from scipy import stats
        rho = stats.spearmanr(main_.drop_mw, main_.adjusted_spread)
        entry["drop_vs_spread_spearman"] = {"rho": float(rho.statistic), "p": float(rho.pvalue)}
        out["thresholds"][thr] = entry
        v.to_csv(ROOT / f"data/curated/derating/validation_{thr}.csv", index=False)
        ev.to_csv(ROOT / f"data/curated/derating/events_{thr}.csv", index=False)
        df.to_csv(ROOT / f"data/curated/derating/response_{thr}.csv", index=False)
        print(f"X>={thr} MW: detected {len(ev)} (midnight {entry['midnight_detected']}, of which NRC {entry['midnight_nrc_matched']}); NRC trips found {entry['nrc_trips_found']}/{entry['nrc_trips_in_span']}; spearman(drop, spread) {rho.statistic:+.2f} p {rho.pvalue:.2f}")
        for name in subsets:
            q = entry[name].get("spread")
            if q:
                print(f"   {name:34s} n={q['n']:3d} mean {q['mean']:+6.2f} median {q['median']:+6.2f} pos {q['positive']:3d} perm p {q['perm_p']:.3f} CI [{q['boot_mean_ci95'][0]:+.1f},{q['boot_mean_ci95'][1]:+.1f}] | RT mean {entry[name]['rt']['mean']:+.2f} p {entry[name]['rt']['perm_p']:.2f}")
    (ROOT / "reports/derating_signal.json").write_text(json.dumps(out, indent=2, default=float))


if __name__ == "__main__":
    main()
