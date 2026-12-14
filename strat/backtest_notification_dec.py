"""Shadow-test a notification-triggered PJM virtual DEC position.

The event loop follows the public Backtesting.py next-bar/fixed-exit pattern,
adapted to PJM's $/MWh day-ahead vs real-time settlement spread. This is an
upper-bound shadow test, not an executable simulation: same-day DAM bids are
closed before the NRC notification arrives.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/curated/trip-response-timing/event_hour_detail.csv"
OUTPUT = ROOT / "strat/output"
HOLD_HOURS = 6
ENTRY_OFFSET = 1  # first full hour after notification's hour
COSTS = (0.0, 0.5, 1.0, 2.0, 5.0)  # assumed round-trip $/MWh


def build_trades(detail: pd.DataFrame) -> pd.DataFrame:
    candidates = detail[(detail.anchor == "notification")
                        & detail.offset_hour.between(ENTRY_OFFSET, ENTRY_OFFSET + HOLD_HOURS - 1)]
    trades = []
    last_exit = {}
    for (period, event_id), rows in candidates.groupby(["period", "event_id"], sort=False):
        rows = rows.sort_values("offset_hour")
        if len(rows) != HOLD_HOURS or rows.offset_hour.tolist() != list(range(ENTRY_OFFSET, ENTRY_OFFSET + HOLD_HOURS)):
            continue
        entry = pd.Timestamp(rows.iloc[0].target_hour_utc)
        exit_time = pd.Timestamp(rows.iloc[-1].target_hour_utc) + timedelta(hours=1)
        if period in last_exit and entry < last_exit[period]:
            continue  # one active 1 MW position per market period
        last_exit[period] = exit_time
        spread = rows.spread.sum()
        relative = rows.spread_anomaly.sum()
        trades.append({
            "period": period, "event_id": event_id,
            "notification_utc": rows.iloc[0].anchor_utc,
            "entry_hour_utc": entry.isoformat(), "exit_hour_utc": exit_time.isoformat(),
            "hours": HOLD_HOURS, "mw": 1.0,
            # DEC buys DA and sells RT, so P&L is sum(RT - DA) = sum(spread).
            "gross_pnl_usd": float(spread),
            "control_adjusted_pnl_usd": float(relative),
            "control_weeks_per_hour_min": int(rows.controls.min()),
        })
    return pd.DataFrame(trades)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    detail = pd.read_csv(SOURCE)
    trades = build_trades(detail)
    if trades.empty:
        raise SystemExit(f"No complete notification trades found in {SOURCE}")
    trades.to_csv(OUTPUT / "trades.csv", index=False)

    summaries = []
    for period, group in trades.groupby("period"):
        for cost in COSTS:
            net = group.gross_pnl_usd - cost * HOLD_HOURS
            summaries.append({
                "period": period, "cost_usd_per_mwh": cost, "trades": len(group),
                "gross_total_usd_per_mw": group.gross_pnl_usd.sum(),
                "net_total_usd_per_mw": net.sum(),
                "gross_mean_usd_per_trade_mw": group.gross_pnl_usd.mean(),
                "net_mean_usd_per_trade_mw": net.mean(),
                "median_net_usd_per_trade_mw": net.median(),
                "win_rate": float((net > 0).mean()),
                "control_adjusted_mean_usd_per_trade_mw": group.control_adjusted_pnl_usd.mean(),
                "control_adjusted_win_rate": float((group.control_adjusted_pnl_usd > 0).mean()),
            })
    summary = pd.DataFrame(summaries)
    summary.to_csv(OUTPUT / "summary.csv", index=False)

    md = [
        "# NRC-notification PJM DEC shadow backtest", "",
        "## Rule", "",
        "When an NRC notice confirms an unplanned reactor trip, buy a 1 MW day-ahead virtual DEC position for the first six complete delivery hours after notification. A DEC earns RT LMP minus DA LMP. Enter at the first full hour after the notification hour; exit after six hours. Use the event-time direction only as a pre-specified hypothesis: a lost generator may make real-time supply tighter than the day-ahead schedule.", "",
        "## Critical execution limitation", "",
        "This is a shadow test of the post-notification settlement spread, not a feasible same-day order. PJM virtual INC/DEC transactions are day-ahead-only. PJM's market timeline closes the day-ahead bid/offer window at 11:00 on the day before delivery; this signal arrives during the outage day. The tested entry therefore uses prices that a new same-day virtual position could not capture. A tradable version must target a later delivery day and establish that the unit is still offline before that day's bid cutoff.", "",
        "## Results", "",
        "P&L is for one 1 MW position, before credit charges and other market-specific costs. Cost rows subtract the assumed round-trip cost per MWh for six MWh. Control-adjusted P&L subtracts the same-hour average from nearby weeks 1–4 before and after, using the timing study's controls.", "",
        "| Period | Assumed cost ($/MWh) | Trades | Mean net ($/trade per MW) | Median net | Win rate | Mean vs controls | % beating controls |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in summary.itertuples():
        md.append(f"| {row.period} | {row.cost_usd_per_mwh:.2f} | {row.trades} | {row.net_mean_usd_per_trade_mw:+.2f} | {row.median_net_usd_per_trade_mw:+.2f} | {row.win_rate:.0%} | {row.control_adjusted_mean_usd_per_trade_mw:+.2f} | {row.control_adjusted_win_rate:.0%} |")
    md += [
        "", "## Interpretation", "",
        "The development period is for inspection; 2023 is the holdout-like validation slice. A few extreme intervals can dominate mean P&L, so the report includes medians and win rates. The validation sample contains only six events. It cannot establish a durable edge. The control comparison is descriptive and does not control fully for weather, load, concurrent outages, auction clearing, or bid selection.", "",
        "This shadow strategy does not use the NRC notification as a public-availability timestamp, model whether a DEC would clear, or account for PJM participant registration, credit, uplift, or detailed transaction charges. It is not a recommendation to trade.", "",
        "## Public references", "",
        "- [FERC order describing PJM virtual DEC settlement](https://www.pjm.com/-/media/DotCom/documents/ferc/orders/2024/20240627-er17-1433-005.ashx): a DEC buys in day-ahead and sells in real-time, profiting when RT exceeds DA.",
        "- [PJM Manual 11, market timeline](https://www.pjm.com/-/media/DotCom/documents/manuals/m11.ashx?la=en#page=21): the day-ahead bid/offer period closes at 11:00 the day before delivery.",
        "- [Backtesting.py documentation](https://kernc.github.io/backtesting.py/doc/backtesting/index.html): public next-bar strategy/backtesting pattern; the trade ledger here is adapted to fixed-MWh PJM settlement rather than using an OHLC engine.",
        "",
        "Reproduce from the project root with `python -m strat.backtest_notification_dec` after generating `data/curated/trip-response-timing/event_hour_detail.csv`.", "",
    ]
    (OUTPUT / "report.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {OUTPUT / 'report.md'}")


if __name__ == "__main__":
    main()
