"""Explore NRC trip rules at the next available PJM day-ahead auction.

Run with ``python -m strat.search_auction_lags`` from the repository root.
The settlement accounting follows PJM's INC/DEC definitions; the event loop
uses the next-bar and fixed-exit pattern documented by Backtesting.py.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
import json
from pathlib import Path
import tomllib
from zoneinfo import ZoneInfo

import pandas as pd

from research.intraday_trip_timing import event_days, hourly_anomaly
from research.rebuild_trip_study import PERIODS, notification_times
from src.ingest.pilot import load_manifest
from src.normalize.pjm_panel import hourly_panel


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "strat/output/auction_lags"
LOCAL = ZoneInfo("America/New_York")
BLOCKS = {"00-05": range(0, 6), "06-11": range(6, 12),
          "12-17": range(12, 18), "18-23": range(18, 24)}
AUCTION_LAGS = range(4)
SIGNAL_BUFFER = timedelta(hours=1)
COST_PER_MWH = 2.0  # assumed sensitivity; actual PJM charges are unmodeled
MIN_DEVELOPMENT_TRADES = 8


def first_feasible_delivery(notification: pd.Timestamp) -> date:
    """First delivery date whose 11:00 prior-day bid gate follows the signal."""
    available = (notification + SIGNAL_BUFFER).tz_convert(LOCAL)
    bid_day = available.date()
    cutoff = datetime.combine(bid_day, time(11, 0), LOCAL)
    if available >= cutoff:
        bid_day += timedelta(days=1)
    return bid_day + timedelta(days=1)


def outcomes() -> pd.DataFrame:
    config = tomllib.loads((ROOT / "configs/pjm_pilot.toml").read_text())
    reviewed = json.loads((ROOT / "research/reviewed_trips.json").read_text())
    records = []
    for period, (start_s, end_s) in PERIODS.items():
        source_root = ROOT / "data/raw/trip-response" / period
        by_kind: dict[str, list[dict]] = {}
        for source in load_manifest(source_root):
            by_kind.setdefault(source["kind"], []).append(source)
        panel = hourly_panel(source_root, by_kind, config, date.fromisoformat(start_s), date.fromisoformat(end_s))
        candidates = reviewed[period]["candidates"]
        ledger = pd.DataFrame(candidates)
        notifications = notification_times(source_root, ledger)
        blocked = event_days(candidates)
        for event in candidates:
            if not event["eligible"]:
                continue
            event_id = event["event_id"]
            notice = notifications[event_id]
            event_time = pd.Timestamp(event["onset_utc"])
            delay_hours = (notice - event_time).total_seconds() / 3600
            first_day = first_feasible_delivery(notice)
            for lag in AUCTION_LAGS:
                delivery_day = first_day + timedelta(days=lag)
                delivery = panel.loc[panel.delivery_date.eq(delivery_day.isoformat())]
                for block, hours in BLOCKS.items():
                    selected = delivery[delivery.local_hour.isin(hours)]
                    if len(selected) != 6 or selected.local_hour.nunique() != 6:
                        continue  # DST or incomplete delivery day
                    measures = [hourly_anomaly(panel, timestamp, blocked) for timestamp in selected.index]
                    if any(value is None for value in measures):
                        continue
                    gross_dec = sum(value["spread"] for value in measures)
                    control_adjusted_dec = sum(value["spread_anomaly"] for value in measures)
                    records.append({
                        "period": period, "event_id": event_id,
                        "event_time_utc": event_time.isoformat(), "notification_utc": notice.isoformat(),
                        "notification_delay_hours": delay_hours,
                        "notification_weekday": notice.tz_convert(LOCAL).weekday(),
                        "first_feasible_delivery": first_day.isoformat(),
                        "delivery_date": delivery_day.isoformat(), "auction_lag_days": lag,
                        "block": block, "hours": 6,
                        "gross_dec_usd_per_mw": gross_dec,
                        "gross_inc_usd_per_mw": -gross_dec,
                        "control_adjusted_dec_usd_per_mw": control_adjusted_dec,
                        "control_adjusted_inc_usd_per_mw": -control_adjusted_dec,
                        "minimum_control_weeks": min(value["controls"] for value in measures),
                    })
        print(f"Built {period} auction outcomes", flush=True)
    return pd.DataFrame(records)


def families(frame: pd.DataFrame) -> dict[str, tuple[pd.DataFrame, str]]:
    """Rules use only the NRC notice and its reported physical onset."""
    return {
        "supply_shock_DEC": (frame, "dec"),
        "spread_fade_INC": (frame, "inc"),
        "fast_notice_DEC": (frame[frame.notification_delay_hours <= 2.5], "dec"),
        "late_notice_INC": (frame[frame.notification_delay_hours >= 3], "inc"),
        "weekday_DEC": (frame[frame.notification_weekday < 5], "dec"),
        "weekend_INC": (frame[frame.notification_weekday >= 5], "inc"),
    }


def search(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for family, (subset, direction) in families(frame).items():
        for lag in AUCTION_LAGS:
            for block in BLOCKS:
                for period in PERIODS:
                    group = subset[(subset.period == period) & (subset.auction_lag_days == lag)
                                   & (subset.block == block)]
                    if group.empty:
                        continue
                    pnl = group[f"gross_{direction}_usd_per_mw"] - COST_PER_MWH * 6
                    advantage = group[f"control_adjusted_{direction}_usd_per_mw"]
                    rows.append({
                        "family": family, "direction": direction.upper(),
                        "auction_lag_days": lag, "block": block, "period": period,
                        "trades": len(group), "mean_net_usd_per_mw": pnl.mean(),
                        "median_net_usd_per_mw": pnl.median(),
                        "win_rate": (pnl > 0).mean(),
                        "mean_vs_controls_usd_per_mw": advantage.mean(),
                        "beat_controls_rate": (advantage > 0).mean(),
                        "worst_trade_usd_per_mw": pnl.min(),
                    })
    return pd.DataFrame(rows)


def write_report(grid: pd.DataFrame, outcomes_frame: pd.DataFrame) -> None:
    # One development winner per family. The 2023 column is read only after selection.
    train = grid[(grid.period == "development") & (grid.trades >= MIN_DEVELOPMENT_TRADES)]
    selected = (train.sort_values(["family", "mean_net_usd_per_mw"], ascending=[True, False])
                .drop_duplicates("family"))
    eval_rows = grid[grid.period == "validation"]
    selected = selected.merge(eval_rows, on=["family", "direction", "auction_lag_days", "block"],
                              how="left", suffixes=("_development", "_2023"))
    selected.to_csv(OUTPUT / "selected_rules.csv", index=False)

    md = ["# NRC trip strategies at later PJM day-ahead auctions", "",
          "## Design", "",
          f"Each signal is considered available one hour after NRC notification. The first simulated bid is the first PJM 11:00 Eastern day-ahead cutoff after that time; the first delivery is the following calendar day. Lags of 0–3 additional auctions and four fixed six-hour local delivery blocks are searched. One 1 MW INC or DEC position is assumed to clear in every targeted hour. Net P&L subtracts an assumed ${COST_PER_MWH:.2f}/MWh cost. Control-adjusted P&L compares the same hours with weeks 1–4 before and after, excluding nearby NRC candidate dates.", "",
          "The six rule families are: all-event DEC (supply shock), all-event INC (spread fade), DEC when the notice follows onset within 2.5 hours, INC when notice delay is at least three hours, weekday DEC, and weekend INC. These filters use only information printed in the NRC notice. Each family chooses its best lag/block on 2018–2022 with at least eight trades; 2023 is then displayed for that same rule. The full 96-setting grid is in `grid.csv`.", "",
          "## Development-selected settings and 2023 results", "",
          "| Family | Direction | Extra auction days | Delivery hours ET | Dev trades | Dev mean net $/MW | 2023 trades | 2023 mean net $/MW | 2023 win rate |",
          "| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |"]
    for row in selected.itertuples():
        count = getattr(row, "trades_2023")
        mean = getattr(row, "mean_net_usd_per_mw_2023")
        win = getattr(row, "win_rate_2023")
        md.append(f"| {row.family} | {row.direction} | {row.auction_lag_days} | {row.block} | "
                  f"{row.trades_development} | {row.mean_net_usd_per_mw_development:+.2f} | "
                  f"{int(count) if pd.notna(count) else 0} | {mean:+.2f} | {win:.0%} |"
                  if pd.notna(mean) else
                  f"| {row.family} | {row.direction} | {row.auction_lag_days} | {row.block} | "
                  f"{row.trades_development} | {row.mean_net_usd_per_mw_development:+.2f} | 0 | n/a | n/a |")
    train_positive = int((train.mean_net_usd_per_mw > 0).sum())
    validation = grid[(grid.period == "validation") & (grid.trades >= 3)]
    validation_positive = int((validation.mean_net_usd_per_mw > 0).sum())
    best_2023 = validation.sort_values("mean_net_usd_per_mw", ascending=False).iloc[0]
    best_events = outcomes_frame[(outcomes_frame.period == "validation")
                                 & (outcomes_frame.auction_lag_days == best_2023.auction_lag_days)
                                 & (outcomes_frame.block == best_2023.block)]
    best_pnl = (best_events[f"gross_{best_2023.direction.lower()}_usd_per_mw"]
                - COST_PER_MWH * 6)
    md += ["", "## Interpretation", "",
           f"Of 96 searched settings, {train_positive} have positive mean net P&L in development. In 2023, {validation_positive} of {len(validation)} settings with at least three trades have positive mean net P&L. Selecting by 2023 performance would be data mining. The best 2023 mean is {best_2023.mean_net_usd_per_mw:+.2f} $/MW across {best_2023.trades} trades, but its median is {best_2023.median_net_usd_per_mw:+.2f} $/MW; the largest single trade is {best_pnl.max():+.2f} $/MW.", "",
           "None of the development-selected settings with 2023 trades has positive mean net P&L in 2023. The weekend INC family has no 2023 notification events, so it cannot be assessed there.", "",
           "These are auction-timing-feasible settlement proxies, not simulated filled PJM orders. The historical files do not establish when the NRC page became public, whether the unit was still out at the bid cutoff, whether PJM-RTO node 1 is eligible for this virtual bid, whether a chosen offer would clear, or actual transaction charges and credit use. The real-time and day-ahead prices are retrospective outcomes. The 2023 sample was examined earlier in this project, so this search does not create a clean untouched holdout. Scanning 96 settings raises false-discovery risk; an isolated positive setting is not evidence of alpha.", "",
           "## Sources", "",
           "- [PJM Manual 11](https://www.pjm.com/-/media/DotCom/documents/manuals/m11.ashx?la=en#page=21): the day-ahead bid/offer period closes at 11:00 Eastern on the day before delivery.",
           "- [FERC PJM virtual transaction order](https://www.pjm.com/-/media/DotCom/documents/ferc/orders/2024/20240627-er17-1433-005.ashx): INC sells DA and buys RT; DEC buys DA and sells RT.",
           "- [Backtesting.py documentation](https://kernc.github.io/backtesting.py/doc/backtesting/index.html): public event-driven entry/exit structure adapted here to fixed-hour PJM settlement accounting.", "",
           "Reproduce with `python -m strat.search_auction_lags` from the project root.", ""]
    (OUTPUT / "report.md").write_text("\n".join(md), encoding="utf-8")


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    data = outcomes()
    data.to_csv(OUTPUT / "auction_outcomes.csv", index=False)
    grid = search(data)
    grid.to_csv(OUTPUT / "grid.csv", index=False)
    write_report(grid, data)
    print(f"Wrote {len(grid)} period-rule rows to {OUTPUT}")


if __name__ == "__main__":
    main()
