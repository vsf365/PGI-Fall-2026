"""Independent statistical assessment of the reactor-trip -> PJM spread signal.

Reads the published event-level estimates, runs standard small-sample tests,
then builds a placebo null by applying the repo's own estimator to random
non-trip hours. Writes reports/signal_stats.json and figures/*.png.

    python research/signal_stats.py            # from repo root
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
ELLIOTT = "2022:"  # resolved below by max value
DEV = ROOT / "data/curated/pilot/development-backfill-final"
VAL = ROOT / "data/curated/pilot/validation-backfill-final"
B = 20000


def load_events():
    d = json.loads((ROOT / "reports/pjm_trip_response.json").read_text())
    dev = pd.DataFrame(d["development"]["archive"]["events"]).set_index("event")
    val = pd.DataFrame(d["validation"]["archive"]["events"]).set_index("event")
    return dev, val


def describe(x, label):
    x = np.asarray(x, float)
    n = len(x)
    mean, sd = x.mean(), x.std(ddof=1)
    t = stats.ttest_1samp(x, 0)
    try:
        w = stats.wilcoxon(x).pvalue
    except ValueError:
        w = float("nan")
    k = int((x > 0).sum())
    sign_p = stats.binomtest(k, n, 0.5).pvalue
    # sign-flip permutation test on the mean
    flips = RNG.choice([-1, 1], size=(B, n))
    perm_p = float((np.abs((flips * x).mean(1)) >= abs(mean) - 1e-12).mean())
    boots = RNG.choice(x, size=(B, n)).mean(1)
    ci = np.percentile(boots, [2.5, 97.5])
    med_ci = np.percentile(np.median(RNG.choice(x, size=(B, n)), 1), [2.5, 97.5])
    walsh = (x[:, None] + x[None, :])[np.triu_indices(n)] / 2  # Hodges-Lehmann
    return {
        "label": label, "n": n, "mean": mean, "sd": sd, "se": sd / np.sqrt(n),
        "median": float(np.median(x)), "hodges_lehmann": float(np.median(walsh)),
        "trimmed_mean_20": float(stats.trim_mean(x, 0.2)),
        "positive": k, "t_p": float(t.pvalue), "wilcoxon_p": float(w),
        "sign_p": float(sign_p), "perm_p": perm_p,
        "boot_mean_ci95": ci.tolist(), "boot_median_ci95": med_ci.tolist(),
        "cohens_d": mean / sd, "skew": float(stats.skew(x)),
        "excess_kurtosis": float(stats.kurtosis(x)),
        "mad_sd": float(stats.median_abs_deviation(x, scale="normal")),
    }


def placebo_events(n_draw, ledger, panel, real_onsets):
    """Random pseudo-trips scored with the repo's estimator."""
    relevant = ledger.loc[~ledger.exclusion.isin(["outside_pjm", "nrc_retracted", "not_a_trip"])]
    near_real = pd.DatetimeIndex(ledger.onset_utc.dropna())
    idx = panel.index
    lo, hi = idx[24 * 30], idx[-24 * 30]
    hours_of_day = real_onsets.dt.hour.to_numpy()
    rows = []
    while len(rows) < n_draw:
        base = lo + pd.Timedelta(hours=int(RNG.integers(0, (hi - lo) / pd.Timedelta(hours=1))))
        onset = base.floor("D") + pd.Timedelta(hours=int(RNG.choice(hours_of_day)),
                                                minutes=int(RNG.integers(0, 60)))
        if (abs(near_real - onset) < pd.Timedelta(days=3)).any():
            continue
        if any(abs(onset - r["onset_utc"]) < pd.Timedelta(days=2) for r in rows):
            continue  # estimator skips trips within 12h of each other
        rows.append({"event_id": f"P{len(rows)}", "onset_utc": onset, "eligible": True,
                     "exclusion": "", "event_date": onset.date()})
    fake = pd.DataFrame(rows)
    # keep the real ledger so control weeks still avoid real candidates
    keep = ledger[["event_id", "onset_utc", "eligible", "exclusion", "event_date"]].copy()
    keep["eligible"] = False  # real trips are not scored here
    merged = pd.concat([keep, fake], ignore_index=True)
    merged["onset_utc"] = pd.to_datetime(merged.onset_utc, utc=True)
    # real trips stay in the ledger as ineligible, so their days block controls and placebos
    res = ptr.measure(panel, merged, ptr.PRICES["archive"])
    return pd.DataFrame(res["events"])


def main():
    dev, val = load_events()
    elliott_id = dev.adjusted_spread.idxmax()
    dev_x = dev.drop(elliott_id)
    out = {"elliott_event": elliott_id, "samples": {}}
    samples = {
        "dev_all": dev.adjusted_spread, "dev_ex_elliott": dev_x.adjusted_spread,
        "val_2023": val.adjusted_spread,
        "pooled_ex_elliott": pd.concat([dev_x.adjusted_spread, val.adjusted_spread]),
    }
    for k, v in samples.items():
        out["samples"][k] = describe(v.to_numpy(), k)
    out["samples"]["pooled_ex_elliott_rt"] = describe(
        pd.concat([dev_x.adjusted_rt, val.adjusted_rt]).to_numpy(), "pooled_ex_elliott_rt")

    # Development vs validation consistency (ex-Elliott)
    a, b = dev_x.adjusted_spread.to_numpy(), val.adjusted_spread.to_numpy()
    obs = a.mean() - b.mean()
    allv = np.concatenate([a, b])
    perm = [(lambda p: p[:len(a)].mean() - p[len(a):].mean())(RNG.permutation(allv)) for _ in range(B)]
    out["dev_vs_val"] = {"mean_diff": obs, "perm_p": float((np.abs(perm) >= abs(obs)).mean()),
                         "mannwhitney_p": float(stats.mannwhitneyu(a, b).pvalue)}

    # Placebo null
    ledger = pd.read_csv(DEV / "events.csv", parse_dates=["onset_utc"])
    ledger["onset_utc"] = pd.to_datetime(ledger.onset_utc, utc=True)
    panel = pd.read_csv(DEV / "panel.csv", index_col="interval_start_utc", parse_dates=["interval_start_utc"])
    real_on = ledger.loc[ledger.eligible, "onset_utc"]
    pl = placebo_events(350, ledger, panel, real_on)
    null = pl.adjusted_spread.to_numpy()
    out["placebo"] = {
        "n_scored": int(len(null)), "mean": null.mean(), "sd": null.std(ddof=1),
        "median": float(np.median(null)), "mad_sd": float(stats.median_abs_deviation(null, scale="normal")),
        "pct_gt0": float((null > 0).mean()), "q": dict(zip(["1", "5", "25", "75", "95", "99"],
                                                           np.percentile(null, [1, 5, 25, 75, 95, 99]))),
        "excess_kurtosis": float(stats.kurtosis(null)),
    }
    def null_mean_p(obs_mean, n, two=True):
        m = RNG.choice(null, size=(B, n)).mean(1)
        return float((np.abs(m) >= abs(obs_mean)).mean() if two else (m >= obs_mean).mean())
    out["placebo"]["null_mean_p"] = {
        "dev_all_n31": null_mean_p(dev.adjusted_spread.mean(), 31),
        "dev_ex_elliott_n30": null_mean_p(dev_x.adjusted_spread.mean(), 30),
        "val_n6": null_mean_p(val.adjusted_spread.mean(), 6),
        "pooled_n36": null_mean_p(samples["pooled_ex_elliott"].mean(), 36),
    }
    med_obs = float(np.median(samples["pooled_ex_elliott"]))
    med_null = np.median(RNG.choice(null, size=(B, 36)), 1)
    out["placebo"]["pooled_median_p"] = float((np.abs(med_null) >= abs(med_obs)).mean())
    # Share of random hours that look as "extreme" as the Elliott trip
    out["placebo"]["pct_ge_elliott"] = float((null >= dev.adjusted_spread.max()).mean())
    # Power: minimum detectable mean shift at 80% power, using null SD and robust SD
    for tag, sd in (("sd", null.std(ddof=1)), ("mad_sd", out["placebo"]["mad_sd"])):
        out["placebo"][f"mde80_n36_{tag}"] = float((1.96 + 0.8416) * sd / 6)
    # Single-trip usefulness: AUC of trip vs placebo adjusted spread
    tr = samples["pooled_ex_elliott"].to_numpy()
    out["placebo"]["auc_trip_vs_placebo"] = float(stats.mannwhitneyu(tr, null).statistic / (len(tr) * len(null)))

    (ROOT / "reports/signal_stats.json").write_text(json.dumps(out, indent=2, default=float))
    pl.to_csv(ROOT / "reports/placebo_events.csv", index=False)
    figures(dev, dev_x, val, null, elliott_id)
    print(json.dumps(out, indent=1, default=float))


def figures(dev, dev_x, val, null, elliott_id):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig_dir = ROOT / "reports/figures"
    fig_dir.mkdir(exist_ok=True)
    BLUE, GRAY, RED = "#2a6fb0", "#8a8f98", "#c2412d"
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})

    # 1: strip plot of event-level adjusted spreads, clipped for readability
    fig, ax = plt.subplots(figsize=(8, 4))
    groups = [("2018-22\n(ex-Elliott, n=30)", dev_x.adjusted_spread.to_numpy()),
              ("2023\n(n=6)", val.adjusted_spread.to_numpy())]
    for i, (name, v) in enumerate(groups):
        ax.scatter(np.full(len(v), i) + RNG.uniform(-.12, .12, len(v)), v, s=28, color=BLUE, alpha=.8)
        ax.hlines(np.median(v), i - .25, i + .25, color="black", lw=2)
    ax.axhline(0, color=GRAY, lw=1)
    ax.set_xticks([0, 1]); ax.set_xticklabels([g[0] for g in groups])
    ax.set_ylabel("Adjusted spread change ($/MWh)")
    ax.set_title("Individual trips scatter widely around zero; bars = medians", loc="left", fontsize=11)
    ax.text(0.98, 0.97, f"Dec 24 2022 trip (+${dev.adjusted_spread.max():.0f}) omitted",
            transform=ax.transAxes, ha="right", va="top", color=RED, fontsize=9)
    fig.tight_layout(); fig.savefig(fig_dir / "trip_events.png", dpi=160); plt.close(fig)

    # 2: placebo null histogram with trip median
    fig, ax = plt.subplots(figsize=(8, 4))
    lim = np.percentile(null, [1, 99])
    ax.hist(np.clip(null, *lim), bins=60, color=GRAY, alpha=.7)
    med = np.median(np.concatenate([dev_x.adjusted_spread, val.adjusted_spread]))
    ax.axvline(med, color=BLUE, lw=2)
    ax.text(med, ax.get_ylim()[1] * .92, f"  trip median {med:+.1f}", color=BLUE)
    ax.set_xlabel("Adjusted spread change, random non-trip hours ($/MWh; clipped 1-99th pct)")
    ax.set_ylabel("Pseudo-trips")
    ax.set_title("A real trip is indistinguishable from a random hour", loc="left", fontsize=11)
    fig.tight_layout(); fig.savefig(fig_dir / "placebo_null.png", dpi=160); plt.close(fig)


if __name__ == "__main__":
    main()
