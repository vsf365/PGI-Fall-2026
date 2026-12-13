"""Out-of-sample check: do unplanned reactor trips move MISO prices?

Applies the PJM study's estimator unchanged (research.pjm_trip_response.measure)
to MISO hub prices around 12 unplanned trips in 2023-2025, then pools with the
36 PJM trips. Run research/miso_collect.py first.

    python research/miso_study.py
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

DATA = ROOT / "data/curated/miso"
HUBS = ["ARKANSAS.HUB", "ILLINOIS.HUB", "INDIANA.HUB", "LOUISIANA.HUB", "MICHIGAN.HUB", "MINN.HUB", "MS.HUB", "TEXAS.HUB"]
LAGS = [0, 1, 2, 3, 4, 6]


def panel(hubs):
    h = pd.read_csv(DATA / "hubs_hourly.csv", parse_dates=["interval_start_utc"])
    h = h[h.node.isin(hubs)].groupby("interval_start_utc")[["da", "rt"]].mean()
    out = pd.DataFrame({"rt_lmp": h.rt, "archive_spread": h.rt - h.da})
    for col in ("rt_conflict", "da_conflict"):
        out[col] = False
    for col in ("temperature_c", "dewpoint_c", "load_mw"):
        out[col] = np.nan  # MISO weather/load matching is not built
    return out


def ledger(trips, only=None):
    L = pd.DataFrame({"event_id": trips.event_id, "onset_utc": pd.to_datetime(trips.onset_utc, utc=True),
                      "eligible": trips.eligible, "exclusion": trips.exclusion.fillna(""),
                      "event_date": pd.to_datetime(trips.event_date).dt.date})
    if only is not None:
        other = L.event_id != only
        L.loc[other & L.eligible, ["eligible", "exclusion"]] = [False, "outside_pjm"]  # ignored by the estimator
    return L


def measure(pan, L, lag=0, lag_by_onset=None):
    base = ptr.window

    def window(onset):
        extra = lag if lag_by_onset is None else lag_by_onset[onset]
        before = pd.date_range(end=onset.floor("h") - pd.Timedelta(hours=1), periods=6, freq="h")
        after = pd.date_range(start=onset.ceil("h") + pd.Timedelta(hours=extra), periods=6, freq="h")
        return before.append(after)

    ptr.window = window
    try:
        return ptr.measure(pan, L, ptr.PRICES["archive"])
    finally:
        ptr.window = base


def main():
    trips = pd.read_csv(DATA / "trips.csv", parse_dates=["onset_utc", "notified_utc"])
    L = ledger(trips)
    regional = panel(HUBS)
    res = measure(regional, L)
    ev = pd.DataFrame(res["events"]).set_index("event")
    ev = ev.join(trips.set_index("event_id")[["facility", "onset_utc", "notice_lag_hours", "scram_type", "initial_power_pct"]])
    out = {"qualified": res["qualified"], "measured": res["measured"], "exclusions": res["exclusions"], "lags": {}}
    out["events"] = json.loads(ev.reset_index().to_json(orient="records", date_format="iso"))
    out["regional"] = {"spread": describe(ev.adjusted_spread, "miso_spread"), "rt": describe(ev.adjusted_rt, "miso_rt")}

    # nearest-hub price for each plant
    rows = []
    for t in trips[trips.eligible].itertuples():
        r = measure(panel([t.hub]), ledger(trips, only=t.event_id))
        rows += [dict(e, hub=t.hub) for e in r["events"] if e["event"] == t.event_id]
    nh = pd.DataFrame(rows)
    out["nearest_hub"] = {"n": len(nh), "spread": describe(nh.adjusted_spread, "nearest_spread")}

    # delay before acting: fixed hours, and each trip's actual NRC notification delay (rounded up)
    for lag in LAGS:
        r = pd.DataFrame(measure(regional, L, lag=lag)["events"])
        out["lags"][lag] = {"spread": describe(r.adjusted_spread, f"lag{lag}"), "rt": describe(r.adjusted_rt, f"lag{lag}")}
    own = {t.onset_utc: int(np.ceil(t.notice_lag_hours)) for t in trips.itertuples()}
    r = pd.DataFrame(measure(regional, L, lag_by_onset=own)["events"])
    out["notified_lag"] = {"spread": describe(r.adjusted_spread, "notified"), "rt": describe(r.adjusted_rt, "notified")}
    out["notice_lag_hours"] = {"median": float(trips.notice_lag_hours.median()),
                               "min": float(trips.notice_lag_hours.min()), "max": float(trips.notice_lag_hours.max())}

    # pooled with PJM (storm trip excluded, as in the main study)
    d = json.loads((ROOT / "reports/pjm_trip_response.json").read_text())
    pjm = pd.concat([pd.DataFrame(d[k]["archive"]["events"]).set_index("event") for k in ("development", "validation")])
    pjm = pjm.drop(pjm.adjusted_spread.idxmax())
    out["pjm"] = {"spread": describe(pjm.adjusted_spread, "pjm")}
    pooled = np.concatenate([pjm.adjusted_spread, ev.adjusted_spread])
    out["pooled"] = {"spread": describe(pooled, "pooled"),
                     "rt": describe(np.concatenate([pjm.adjusted_rt, ev.adjusted_rt]), "pooled_rt")}
    out["pjm_vs_miso_median_ratio_note"] = "see report"
    (ROOT / "reports/miso_study.json").write_text(json.dumps(out, indent=2, default=float))
    print(json.dumps({k: out[k] for k in ("qualified", "measured", "exclusions", "notice_lag_hours")}, default=float))
    for key in ("regional", "nearest_hub", "pjm", "pooled"):
        s = out[key]["spread"]
        print(key, "n", s["n"], "mean %.2f median %.2f pos %d perm %.3f wil %.3f ci [%.1f, %.1f]" % (
            s["mean"], s["median"], s["positive"], s["perm_p"], s["wilcoxon_p"], *s["boot_mean_ci95"]))
    s = out["regional"]["rt"]; print("regional rt n", s["n"], "mean %.2f median %.2f pos %d perm %.3f" % (s["mean"], s["median"], s["positive"], s["perm_p"]))
    for lag, v in out["lags"].items():
        s, r = v["spread"], v["rt"]
        print("lag", lag, "spread mean %.2f med %.2f p %.3f | rt mean %.2f med %.2f pos %d/%d p %.3f" % (s["mean"], s["median"], s["perm_p"], r["mean"], r["median"], r["positive"], r["n"], r["perm_p"]))
    s, r = out["notified_lag"]["spread"], out["notified_lag"]["rt"]
    print("notified lag spread mean %.2f med %.2f p %.3f | rt mean %.2f med %.2f p %.3f" % (s["mean"], s["median"], s["perm_p"], r["mean"], r["median"], r["perm_p"]))
    print(ev[["facility", "adjusted_spread", "adjusted_rt"]].round(1).to_string())


if __name__ == "__main__":
    main()
