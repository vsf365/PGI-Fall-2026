"""Slide-ready figures for the pitch. Reads published/derived results only.

    python research/make_figures.py      # writes reports/figures/slide_*.png
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/figures"
BLUE, GRAY, ORANGE, INK, MUTED = "#257de0", "#b9bdc6", "#f47230", "#191919", "#666666"
plt.rcParams.update({"font.family": "sans-serif", "font.size": 13, "text.color": INK,
                     "axes.edgecolor": MUTED, "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False})
rng = np.random.default_rng(7)


def events():
    d = json.loads((ROOT / "reports/pjm_trip_response.json").read_text())
    dev = pd.DataFrame(d["development"]["archive"]["events"]).set_index("event")
    val = pd.DataFrame(d["validation"]["archive"]["events"]).set_index("event")
    elliott = dev.adjusted_spread.idxmax()
    return dev.drop(elliott), val, dev.adjusted_spread.max()


def fig_trips(dev, val, elliott_value):
    fig, ax = plt.subplots(figsize=(11, 5.6))
    rows = [("2018–2022", dev.adjusted_spread.to_numpy()), ("2023", val.adjusted_spread.to_numpy())]
    for i, (name, v) in enumerate(rows):
        y = np.full(len(v), i) + rng.uniform(-.17, .17, len(v))
        ax.scatter(v, y, s=60, color=BLUE, alpha=.75, edgecolor="white", linewidth=1, zorder=3)
        m = np.median(v)
        ax.plot([m, m], [i - .3, i + .3], color=INK, lw=3, zorder=4)
        ax.text(m, i - .36, f"median {m:+.1f}", ha="center", va="bottom", fontsize=12)
        ax.text(-98, i, f"{name}\n{len(v)} trips", ha="right", va="center", fontsize=13, color=INK)
    ax.axvline(0, color=MUTED, lw=1.2, zorder=1)
    ax.set_xlim(-95, 105); ax.set_ylim(1.6, -.65)
    ax.set_yticks([]); ax.spines["left"].set_visible(False)
    ax.set_xlabel("Spread change vs. normal weeks ($/MWh); right of zero = spread widened")
    ax.annotate(f"Not shown: Dec 24, 2022 storm trip, +${elliott_value:,.0f}\n(grid emergency, can't separate trip from storm)",
                xy=(104, .95), ha="right", va="center", color="#b3501c", fontsize=12)
    ax.set_title("Trips land on both sides of zero: 17 of 36 widened the spread", loc="left",
                 fontsize=16, fontweight="bold", pad=16)
    fig.text(.01, .01, "Source: team's reviewed trip estimates (commit 44e02e5). Each dot is one unplanned reactor trip.",
             fontsize=10, color=MUTED)
    fig.tight_layout(rect=(.1, .03, 1, 1)); fig.savefig(OUT / "slide_1_trips.png", dpi=200); plt.close(fig)


def fig_placebo(dev, val):
    null = pd.read_csv(ROOT / "reports/placebo_events.csv").adjusted_spread.to_numpy()
    trips = np.concatenate([dev.adjusted_spread, val.adjusted_spread])
    lo, hi = -60, 60
    fig, (ax, rug) = plt.subplots(2, 1, figsize=(11, 5.8), sharex=True,
                                  gridspec_kw={"height_ratios": [6, 1], "hspace": .08})
    ax.hist(np.clip(null, lo, hi), bins=np.arange(lo, hi + 2, 2), color=GRAY, zorder=2)
    top = ax.get_ylim()[1]
    for a_ in (ax, rug):
        a_.axvline(np.median(null), color=MUTED, lw=1.5, ls="--")
        a_.axvline(np.median(trips), color=BLUE, lw=2.5)
    ax.text(-22, top * .93, f"random hours\nmedian {np.median(null):+.1f}", ha="right", va="top", color=MUTED, fontsize=12)
    ax.text(14, top * .93, f"real trips\nmedian {np.median(trips):+.1f}", ha="left", va="top", color=BLUE, fontsize=12, fontweight="bold")
    ax.set_xlim(lo, hi); ax.set_ylim(0, top)
    ax.set_ylabel("Random hours (count)")
    ax.tick_params(labelbottom=False)
    rug.scatter(np.clip(trips, lo, hi), np.zeros(len(trips)), s=55, color=BLUE, alpha=.75, edgecolor="white", linewidth=1, zorder=3)
    rug.set_ylim(-1, 1); rug.set_yticks([]); rug.spines["left"].set_visible(False)
    rug.set_ylabel("36 real\ntrips", rotation=0, ha="right", va="center", color=BLUE, fontsize=12, fontweight="bold")
    rug.set_xlabel("Spread change vs. normal weeks ($/MWh); values beyond ±60 are drawn at the edge")
    fig.suptitle("A real trip looks like a random hour", x=.01, ha="left", fontsize=17, fontweight="bold")
    fig.text(.01, .01, f"Grey bars: {len(null)} random non-trip hours scored with the same method. Blue dots: the 36 real trips (storm trip excluded).",
             fontsize=10, color=MUTED)
    fig.subplots_adjust(left=.11, right=.98, top=.9, bottom=.14)
    fig.savefig(OUT / "slide_2_placebo.png", dpi=200); plt.close(fig)


def fig_lag():
    d = json.loads((ROOT / "reports/lag_strategy.json").read_text())["lags"]
    lags = sorted(map(int, d))
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.2), sharey=True)
    for ax, key, title in zip(axes, ("spread", "rt"), ("Spread (real-time minus day-ahead)", "Real-time price")):
        mean = np.array([d[str(l)][key]["mean"] for l in lags])
        ci = np.array([d[str(l)][key]["boot_ci95"] for l in lags])
        x = np.arange(len(lags))
        ax.axhline(0, color=MUTED, lw=1.2)
        ax.vlines(x, ci[:, 0], ci[:, 1], color=BLUE, lw=3, alpha=.45)
        ax.scatter(x, mean, s=70, color=BLUE, zorder=3)
        ax.set_xticks(x); ax.set_xticklabels([f"{l}h" for l in lags])
        ax.set_title(title, loc="left", fontsize=14)
        ax.set_xlabel("Delay before acting on the trip")
    axes[0].set_ylabel("Mean change vs. normal weeks ($/MWh)")
    fig.suptitle("Acting late doesn't create an edge: every interval includes zero", x=.01, ha="left",
                 fontsize=17, fontweight="bold")
    fig.text(.01, .01, "Dot = mean over 36 trips; bar = 95% bootstrap interval. No delay from 0 to 12 hours is significant (12 tests, uncorrected).",
             fontsize=10, color=MUTED)
    fig.tight_layout(rect=(0, .04, 1, .94)); fig.savefig(OUT / "slide_3_delay.png", dpi=200); plt.close(fig)


def fig_miso(dev, val):
    m = json.loads((ROOT / "reports/miso_study.json").read_text())
    mv = np.array([e["adjusted_spread"] for e in m["events"]])
    pv = np.concatenate([dev.adjusted_spread, val.adjusted_spread])
    fig, ax = plt.subplots(figsize=(11, 4.8))
    for i, (name, v) in enumerate([("PJM\n36 trips", pv), ("MISO\n11 trips", mv)]):
        y = np.full(len(v), i) + rng.uniform(-.14, .14, len(v))
        ax.scatter(np.clip(v, -40, 40), y, s=70, color=BLUE, alpha=.75, edgecolor="white", linewidth=1, zorder=3)
        med = np.median(v)
        ax.plot([med, med], [i - .3, i + .3], color=INK, lw=3, zorder=4)
        ax.text(med, i - .36, f"median {med:+.1f}", ha="center", va="bottom", fontsize=12)
        ax.text(-42, i, name, ha="right", va="center", fontsize=13)
    ax.axvline(0, color=MUTED, lw=1.2, zorder=1)
    ax.set_xlim(-40, 40); ax.set_ylim(1.55, -.65); ax.set_yticks([]); ax.spines["left"].set_visible(False)
    ax.set_xlabel("Spread change vs. normal weeks ($/MWh); values beyond ±40 drawn at the edge")
    fig.suptitle("A second market agrees: no consistent widening", x=.01, ha="left", fontsize=16, fontweight="bold")
    fig.text(.01, .01, "MISO price = average of the 8 MISO trading hubs. PJM sample excludes the Dec 24, 2022 storm trip.", fontsize=10, color=MUTED)
    fig.tight_layout(rect=(.02, .03, .98, .94)); fig.savefig(OUT / "slide_4_miso.png", dpi=200); plt.close(fig)


if __name__ == "__main__":
    dev, val, ev = events()
    fig_trips(dev, val, ev); fig_placebo(dev, val); fig_lag(); fig_miso(dev, val)
    print("wrote", sorted(p.name for p in OUT.glob("slide_*.png")))
