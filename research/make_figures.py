"""Slide-ready figures styled to match the group pitch deck.

Deck theme: white background, navy (#0a1628) rounded callouts with white bold
text, Roboto, red (#cc0000) as the single accent for the trip itself.

    python research/make_figures.py      # writes reports/figures/slide_*.png
"""
import json
import urllib.request
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/figures"
FONTS = ROOT / "research/fonts"
NAVY, RED, GRAY, LIGHT, INK = "#0a1628", "#cc0000", "#595959", "#c9ccd2", "#1d2330"
FONT_URL = "https://raw.githubusercontent.com/google/roboto/main/src/hinted/Roboto-{}.ttf"
rng = np.random.default_rng(7)


def setup_fonts():
    FONTS.mkdir(exist_ok=True)
    try:
        for weight in ("Regular", "Medium", "Bold"):
            path = FONTS / f"Roboto-{weight}.ttf"
            if not path.exists():
                urllib.request.urlretrieve(FONT_URL.format(weight), path)
            font_manager.fontManager.addfont(str(path))
        family = "Roboto"
    except Exception:  # offline: fall back to a clean system sans-serif
        family = "DejaVu Sans"
    plt.rcParams.update({"font.family": family, "font.size": 13, "text.color": INK,
                         "axes.edgecolor": LIGHT, "axes.labelcolor": GRAY, "xtick.color": GRAY,
                         "ytick.color": GRAY, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.linewidth": 1.2, "figure.facecolor": "white", "axes.facecolor": "white"})


def callout(fig, text, source=None):
    """The deck's navy rounded statement box, used as each chart's headline."""
    fig.add_artist(FancyBboxPatch((0.012, 0.865), 0.976, 0.12, boxstyle="round,pad=0,rounding_size=0.025",
                                  transform=fig.transFigure, facecolor=NAVY, edgecolor="none"))
    fig.text(0.03, 0.925, text, color="white", fontsize=18, fontweight="bold", va="center", ha="left")
    if source:
        fig.text(0.014, 0.012, source, fontsize=10, color=GRAY, ha="left", va="bottom")


def new_fig(w=12.5, h=5.6):
    return plt.subplots(figsize=(w, h))


def finish(fig, name, top=0.83, bottom=0.14, left=0.06, right=0.975):
    fig.subplots_adjust(top=top, bottom=bottom, left=left, right=right)
    fig.savefig(OUT / name, dpi=200)
    plt.close(fig)


def events():
    d = json.loads((ROOT / "reports/pjm_trip_response.json").read_text())
    dev = pd.DataFrame(d["development"]["archive"]["events"]).set_index("event")
    val = pd.DataFrame(d["validation"]["archive"]["events"]).set_index("event")
    elliott = dev.adjusted_spread.idxmax()
    return dev.drop(elliott), val, dev.adjusted_spread.max()


def strip(ax, rows, xlim):
    """Rows of dots (one per trip) with a navy median tick and direct labels."""
    for i, (name, values, mk) in enumerate(rows):
        v = np.asarray(values)
        y = np.full(len(v), i) + rng.uniform(-.16, .16, len(v))
        ax.scatter(np.clip(v, *xlim), y, s=80, color=RED, alpha=.8, marker=mk, edgecolor="white", linewidth=1, zorder=3)
        med = np.median(v)
        ax.plot([med, med], [i - .3, i + .3], color=NAVY, lw=3.5, zorder=4, solid_capstyle="butt")
        ax.text(med, i - .36, f"median {med:+.1f}", ha="center", va="bottom", fontsize=12, fontweight="bold", color=NAVY,
                bbox=dict(facecolor="white", edgecolor="none", pad=1.5), zorder=5)
        ax.text(xlim[0] - (xlim[1] - xlim[0]) * .02, i, name, ha="right", va="center", fontsize=13, color=INK, fontweight="medium")
    ax.axvline(0, color=GRAY, lw=1.3, zorder=1)
    ax.set_xlim(*xlim)
    ax.set_ylim(len(rows) - .45, -.7)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)


def fig_trips(dev, val, elliott_value):
    fig, ax = new_fig()
    callout(fig, "Trips land on both sides of zero: 17 of 36 widened the spread",
            "Source: PJM trip estimates, 2018–2023. Each dot is one unplanned reactor trip.")
    strip(ax, [("PJM 2018–22\n30 trips", dev.adjusted_spread, "o"), ("PJM 2023\n6 trips", val.adjusted_spread, "o")], (-90, 105))
    ax.set_xlabel("Spread change vs. normal weeks ($/MWh)   ·   right of zero = spread widened")
    ax.text(104, 1.0, f"Not shown: Dec 24, 2022 storm trip, +${elliott_value:,.0f}\n(grid emergency; trip and storm can't be separated)",
            ha="right", va="center", color=RED, fontsize=12)
    finish(fig, "slide_1_trips.png", left=0.15, bottom=0.17)


def fig_placebo(dev, val):
    null = pd.read_csv(ROOT / "reports/placebo_events.csv").adjusted_spread.to_numpy()
    trips = np.concatenate([dev.adjusted_spread, val.adjusted_spread])
    lo, hi = -60, 60
    fig, (ax, rug) = plt.subplots(2, 1, figsize=(12.5, 5.6), sharex=True, gridspec_kw={"height_ratios": [6, 1], "hspace": .1})
    callout(fig, "A real trip looks like a random hour",
            f"Grey bars: {len(null)} random non-trip hours scored with the same method. Red dots: the 36 real trips (storm trip excluded).")
    ax.hist(np.clip(null, lo, hi), bins=np.arange(lo, hi + 2, 2), color=LIGHT, zorder=2)
    top = ax.get_ylim()[1]
    for a in (ax, rug):
        a.axvline(np.median(null), color=NAVY, lw=1.8, ls="--")
        a.axvline(np.median(trips), color=RED, lw=2.8)
    ax.text(-20, top * .93, f"random hours\nmedian {np.median(null):+.1f}", ha="right", va="top", color=NAVY, fontsize=13, fontweight="bold")
    ax.text(13, top * .93, f"real trips\nmedian {np.median(trips):+.1f}", ha="left", va="top", color=RED, fontsize=13, fontweight="bold")
    ax.set_xlim(lo, hi); ax.set_ylim(0, top); ax.set_ylabel("Random hours (count)"); ax.tick_params(labelbottom=False)
    rug.scatter(np.clip(trips, lo, hi), np.zeros(len(trips)), s=70, color=RED, alpha=.8, edgecolor="white", linewidth=1, zorder=3)
    rug.set_ylim(-1, 1); rug.set_yticks([]); rug.spines["left"].set_visible(False)
    rug.set_ylabel("36 real\ntrips", rotation=0, ha="right", va="center", color=RED, fontsize=12, fontweight="bold")
    rug.set_xlabel("Spread change vs. normal weeks ($/MWh); values beyond ±60 are drawn at the edge")
    finish(fig, "slide_2_placebo.png", top=0.82, bottom=0.15, left=0.09)


def fig_lag():
    d = json.loads((ROOT / "reports/lag_strategy.json").read_text())["lags"]
    lags = sorted(map(int, d))
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.6), sharey=True)
    callout(fig, "Acting late doesn't create an edge: every interval includes zero",
            "Dot = mean over 36 PJM trips; bar = 95% bootstrap interval. No delay from 0 to 12 hours is significant (12 tests, uncorrected).")
    for ax, key, title in zip(axes, ("spread", "rt"), ("Spread (real-time minus day-ahead)", "Real-time price")):
        mean = np.array([d[str(l)][key]["mean"] for l in lags])
        ci = np.array([d[str(l)][key]["boot_ci95"] for l in lags])
        x = np.arange(len(lags))
        ax.axhline(0, color=GRAY, lw=1.3)
        ax.vlines(x, ci[:, 0], ci[:, 1], color=NAVY, lw=3, alpha=.85)
        ax.scatter(x, mean, s=95, color=RED, zorder=3, edgecolor="white", linewidth=1.2)
        ax.set_xticks(x); ax.set_xticklabels([f"{l}h" for l in lags])
        ax.set_title(title, loc="left", fontsize=14, fontweight="bold", color=NAVY, pad=8)
        ax.set_xlabel("Delay before acting on the trip")
    axes[0].set_ylabel("Mean change vs. normal weeks ($/MWh)")
    finish(fig, "slide_3_delay.png", top=0.78, bottom=0.17, left=0.07)


def fig_miso(dev, val):
    m = json.loads((ROOT / "reports/miso_study.json").read_text())
    mv = np.array([e["adjusted_spread"] for e in m["events"]])
    pv = np.concatenate([dev.adjusted_spread, val.adjusted_spread])
    fig, ax = new_fig(12.5, 5.0)
    callout(fig, "A second market agrees: no consistent widening",
            "MISO price = average of the 8 MISO trading hubs. PJM sample excludes the Dec 24, 2022 storm trip.")
    strip(ax, [("PJM\n36 trips", pv, "o"), ("MISO\n11 trips", mv, "D")], (-40, 40))
    ax.set_xlabel("Spread change vs. normal weeks ($/MWh); values beyond ±40 drawn at the edge")
    finish(fig, "slide_4_miso.png", top=0.80, bottom=0.17, left=0.10)


def fig_elliott():
    p = pd.read_csv(ROOT / "data/curated/pilot/development-backfill-final/panel.csv", parse_dates=["interval_start_utc"],
                    usecols=["interval_start_utc", "da_archive_lmp", "rt_lmp"]).set_index("interval_start_utc")
    w = p.loc["2022-12-23 12:00":"2022-12-25 12:00"]
    t = w.index.tz_convert("America/New_York")
    trip = pd.Timestamp("2022-12-24 07:22", tz="UTC").tz_convert("America/New_York")
    fig, ax = new_fig()
    callout(fig, "Dec 24, 2022: real-time prices were spiking for hours before the trip",
            "Source: PJM RTO hourly prices. Day-ahead price set the day before; real-time is the price as it happened. Times Eastern.")
    ax.plot(t, w.da_archive_lmp, color=NAVY, lw=2.6)
    ax.plot(t, w.rt_lmp, color=RED, lw=2.6)
    ax.axvline(trip, color=GRAY, lw=1.6, ls="--")
    peak = w.rt_lmp.idxmax().tz_convert("America/New_York")
    ax.annotate(f"peak ${w.rt_lmp.max():,.0f}/MWh\n9 hours before the trip", xy=(peak, w.rt_lmp.max()), xytext=(-12, -4),
                textcoords="offset points", ha="right", va="top", fontsize=12, fontweight="bold", color=RED)
    ax.text(trip - pd.Timedelta(minutes=50), 3950, "Salem 2 trips\n2:22 am", ha="right", va="top", fontsize=12, color=GRAY, fontweight="bold")
    ax.text(t[-1], w.da_archive_lmp.iloc[-1] + 130, "day-ahead", ha="right", va="bottom", fontsize=13, fontweight="bold", color=NAVY)
    k = int(np.argmin(np.abs(np.asarray(w.rt_lmp) - 850)[30:40])) + 30
    ax.text(t[k], w.rt_lmp.iloc[k] + 260, "real-time", ha="left", va="bottom", fontsize=13, fontweight="bold", color=RED)
    ax.set_ylabel("Price ($/MWh)")
    ax.set_xticks(t[::6])
    ax.set_xticklabels([x.strftime("%b %-d\n%-I%p").replace("AM", "am").replace("PM", "pm") for x in t[::6]], fontsize=11)
    ax.set_ylim(0, 4000)
    finish(fig, "slide_5_elliott.png", left=0.07)


def fig_derating_hours():
    d = pd.read_csv(ROOT / "data/curated/derating/nuclear_hourly.csv", parse_dates=["interval_start_utc"])
    p = d[d.ba == "PJM"].set_index("interval_start_utc").nuclear_mw
    p = p.reindex(pd.date_range(p.index.min(), p.index.max(), freq="h"))
    step = p.shift(-1) - p.shift(1)
    hours = p.index.tz_convert("America/New_York").hour
    down = pd.Series(hours[(step <= -500).fillna(False).values]).value_counts().reindex(range(24), fill_value=0)
    up = pd.Series(hours[(step >= 500).fillna(False).values]).value_counts().reindex(range(24), fill_value=0)
    fig, ax = new_fig()
    callout(fig, "Big steps in nuclear output cluster at midnight and 10 pm, so we filter them",
            "Source: EIA hourly PJM nuclear generation, mid-2018 to 2026. Step = change of 500 MW or more across one hour. Local (Eastern) time.")
    x = np.arange(24)
    ax.bar(x - .2, down.values, width=.4, color=RED, label="drops")
    ax.bar(x + .2, up.values, width=.4, color=NAVY, label="rises")
    ax.set_xticks(x); ax.set_xticklabels([f"{h}" for h in x]); ax.set_xlabel("Hour of day (local, 0 = midnight)")
    ax.set_ylabel("Number of steps")
    other = int(down.loc[2:18].median())
    ax.text(1.0, up.values[0] * .98, f"Midnight: {down.values[0]} drops and {up.values[0]} rises, about half persist;\nwe set non-trip midnight steps aside", ha="left", va="top", fontsize=13, color=INK, fontweight="bold")
    ax.text(1.0, up.values[0] * .78, f"10 pm: {down.values[22]} drops, but ~90% reverse within 8 hours,\nso the sustained-drop rule already ignores them", ha="left", va="top", fontsize=13, color=INK, fontweight="bold")
    ax.text(1.0, up.values[0] * .58, f"Other hours: about {other} drops each", ha="left", va="top", fontsize=13, color=GRAY, fontweight="bold")
    ax.text(23.6, up.values[0] * .98, "drops", ha="right", va="top", color=RED, fontsize=13, fontweight="bold")
    ax.text(23.6, up.values[0] * .88, "rises", ha="right", va="top", color=NAVY, fontsize=13, fontweight="bold")
    finish(fig, "slide_6_derating_hours.png", left=0.07)


def fig_derating_results():
    d = json.loads((ROOT / "reports/derating_signal.json").read_text())["thresholds"]
    rows = [("derates_non_midnight", "Unexplained derates"), ("nrc_trips", "Known NRC trips"), ("ex_midnight", "All events (midnight steps removed)")]
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.6), sharey=True)
    callout(fig, "More events, same answer: no consistent price move after a derating",
            "Dot = mean spread change vs. normal weeks; bar = 95% bootstrap interval. n = events. PJM 2018–2023, storm week excluded.")
    for ax, thr in zip(axes, ("500", "1000")):
        for i, (key, label) in enumerate(rows):
            q = d[thr][key]["spread"]
            lo, hi = q["boot_mean_ci95"]
            ax.plot([lo, hi], [i, i], color=NAVY, lw=3.2, solid_capstyle="round")
            ax.scatter([q["mean"]], [i], s=110, color=RED, zorder=3, edgecolor="white", linewidth=1.2)
            ax.text(hi + 0.8, i - .02, f"n={q['n']}", va="center", fontsize=12, color=GRAY)
        ax.axvline(0, color=GRAY, lw=1.3)
        ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[1] for r in rows], fontsize=13)
        ax.set_ylim(len(rows) - .4, -.6)
        ax.set_xlim(-24, 14)
        ax.set_title(f"Drop of {thr} MW or more", loc="left", fontsize=14, fontweight="bold", color=NAVY, pad=8)
        ax.set_xlabel("Spread change ($/MWh)")
    finish(fig, "slide_7_derating_results.png", top=0.78, bottom=0.17, left=0.27)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    setup_fonts()
    dev, val, ev = events()
    fig_trips(dev, val, ev); fig_placebo(dev, val); fig_lag(); fig_miso(dev, val); fig_elliott()
    if (ROOT / "data/curated/derating/nuclear_hourly.csv").exists() and (ROOT / "reports/derating_signal.json").exists():
        fig_derating_hours(); fig_derating_results()
    print("wrote", sorted(p.name for p in OUT.glob("slide_*.png")))
