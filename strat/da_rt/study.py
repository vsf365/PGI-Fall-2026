"""Offline, non-event PJM day-ahead virtual spread study.

Run from the project root: python -m strat.da_rt.study
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = HERE / "output"
BLOCKS = ("00-05", "06-11", "12-17", "18-23")
RULES = ("always_inc", "always_dec", "rolling_28", "weekday_4", "reversal_4", "blend")
COST = 2.0  # assumed dollars per MWh, including all charges; sensitivity below
THRESHOLD = 4.0  # forecast magnitude needed to trade, in dollars per MWh


def load_blocks() -> pd.DataFrame:
    paths = sorted((ROOT / "data/curated/pilot").glob("*-backfill-final/panel.csv"))
    if len(paths) != 2:
        raise FileNotFoundError("Expected the development and validation pilot panels")
    cols = ["interval_start_utc", "delivery_date", "local_hour", "da_archive_lmp",
            "rt_lmp", "settled_spread", "da_conflict", "rt_conflict", "settled_conflict"]
    hourly = pd.concat([pd.read_csv(p, usecols=cols) for p in paths], ignore_index=True)
    hourly["block"] = pd.cut(hourly.local_hour, [-1, 5, 11, 17, 23], labels=BLOCKS).astype(str)
    hourly["spread"] = hourly.rt_lmp - hourly.da_archive_lmp
    hourly.loc[hourly.da_conflict | hourly.rt_conflict, "spread"] = np.nan
    hourly.loc[hourly.settled_conflict, "settled_spread"] = np.nan
    grouped = hourly.groupby(["delivery_date", "block"], observed=True).agg(
        hours=("spread", "size"), valid=("spread", "count"),
        spread=("spread", "mean"), settled_valid=("settled_spread", "count"),
        settled_spread=("settled_spread", "mean"),
    ).reset_index()
    # DST days do not contain exactly six physical hours in one of these blocks.
    grouped.loc[grouped.hours.ne(6) | grouped.valid.ne(6), "spread"] = np.nan
    grouped.loc[grouped.settled_valid.ne(6), "settled_spread"] = np.nan
    grouped["date"] = pd.to_datetime(grouped.delivery_date)
    return grouped.sort_values(["block", "date"]).reset_index(drop=True)


def features(frame: pd.DataFrame) -> pd.DataFrame:
    """Each forecast for D uses only observations from D-4 or earlier."""
    data = frame.copy()
    data["weekday"] = data.date.dt.weekday
    for block in BLOCKS:
        ix = data.index[data.block.eq(block)]
        values = data.loc[ix].set_index("date").spread
        # Reindex to all calendar days so a missing block never shifts the clock.
        full = values.asfreq("D")
        old = full.shift(4)
        data.loc[ix, "rolling_28"] = old.rolling(28, min_periods=21).median().to_numpy()
        data.loc[ix, "weekday_4"] = pd.concat(
            [full.shift(7 * week) for week in (1, 2, 3, 4)], axis=1
        ).median(axis=1).to_numpy()
        data.loc[ix, "reversal_4"] = (-full.shift(4)).to_numpy()
    data["blend"] = (data.rolling_28 + data.weekday_4) / 2
    return data


def position(rule: str, frame: pd.DataFrame) -> np.ndarray:
    if rule == "always_inc":
        return np.full(len(frame), -1, dtype=int)
    if rule == "always_dec":
        return np.full(len(frame), 1, dtype=int)
    signal = frame[rule].to_numpy(dtype=float)
    return np.where(signal > THRESHOLD, 1, np.where(signal < -THRESHOLD, -1, 0))


def pnl_rows(data: pd.DataFrame, cost: float = COST) -> pd.DataFrame:
    rows = []
    for rule in RULES:
        part = data[["delivery_date", "date", "block", "spread", "settled_spread"]].copy()
        part["rule"] = rule
        part["position"] = position(rule, data)
        part["forecast"] = np.nan if rule.startswith("always") else data[rule].to_numpy()
        part["gross_usd_per_mw"] = part.position * part.spread * 6
        part["net_usd_per_mw"] = part.gross_usd_per_mw - abs(part.position) * cost * 6
        part["settled_net_usd_per_mw"] = part.position * part.settled_spread * 6 - abs(part.position) * cost * 6
        part.loc[part.spread.isna(), ["gross_usd_per_mw", "net_usd_per_mw"]] = np.nan
        part.loc[part.settled_spread.isna(), "settled_net_usd_per_mw"] = np.nan
        rows.append(part)
    return pd.concat(rows, ignore_index=True)


def daily(rows: pd.DataFrame, rule: str, start: str, end: str, column="net_usd_per_mw") -> pd.Series:
    subset = rows[(rows.rule == rule) & rows.delivery_date.ge(start) & rows.delivery_date.lt(end)]
    # Require all four blocks; no implicit zero for a missing outcome.
    by_day = subset.groupby("delivery_date")[column].agg(["sum", "count"])
    return by_day.loc[by_day["count"].eq(4), "sum"]


def stats(series: pd.Series) -> dict:
    if series.empty:
        return {"days": 0}
    values = series.to_numpy(dtype=float)
    fit = sm.OLS(values, np.ones((len(values), 1))).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
    ci = fit.conf_int()[0]
    return {"days": len(values), "mean_usd_per_mw_day": float(values.mean()),
            "median_usd_per_mw_day": float(np.median(values)),
            "total_usd_per_mw": float(values.sum()), "positive_day_rate": float((values > 0).mean()),
            "hac_p_two_sided": float(fit.pvalues[0]),
            "hac_95_ci_mean": [float(ci[0]), float(ci[1])]}


def main() -> None:
    OUT.mkdir(exist_ok=True)
    panel = features(load_blocks())
    rows = pnl_rows(panel)
    dev = ("2018-01-01", "2023-01-01")
    val = ("2023-01-01", "2024-01-01")
    # Selection is based only on development; report all rules on both periods.
    scores = {rule: stats(daily(rows, rule, *dev)) for rule in RULES}
    selected = max(RULES, key=lambda rule: scores[rule]["mean_usd_per_mw_day"])
    # The stronger of two unconditional directions is a simple development-selected baseline.
    baseline = max(("always_inc", "always_dec"), key=lambda rule: scores[rule]["mean_usd_per_mw_day"])
    results = {period: {rule: stats(daily(rows, rule, *window)) for rule in RULES}
               for period, window in (("development", dev), ("validation", val))}
    target = daily(rows, selected, *val)
    bench = daily(rows, baseline, *val)
    common = target.index.intersection(bench.index)
    excess = target.loc[common] - bench.loc[common]
    k = max(1, int(np.ceil(.10 * len(target))))
    removed = target.sort_values(ascending=False).head(k)
    keep = target.drop(removed.index)
    cost_grid = {}
    for fee in (0, 1, 2, 5, 10):
        trial = pnl_rows(panel, fee)
        cost_grid[str(fee)] = stats(daily(trial, selected, *val))
    settled = stats(daily(rows, selected, *val, column="settled_net_usd_per_mw"))
    # 2022 was exceptionally volatile; measure how selection and validation move without it.
    dev_ex_2022 = ("2018-01-01", "2022-01-01")
    ex_scores = {rule: stats(daily(rows, rule, *dev_ex_2022)) for rule in RULES}
    ex_selected = max(RULES, key=lambda rule: ex_scores[rule]["mean_usd_per_mw_day"])
    summary = {"selected": selected, "baseline": baseline, "development": results["development"],
               "validation": results["validation"], "excess_vs_baseline": stats(excess),
               "top_10pct_days_removed": {"removed_days": removed.index.tolist(), "removed_returns": removed.tolist(),
                                          "remaining": stats(keep)},
               "fee_sensitivity": cost_grid, "settled_2023": settled,
               "selection_excluding_2022": ex_selected,
               "validation_of_ex_2022_selection": stats(daily(rows, ex_selected, *val)),
               "observed_blocks": int(panel.spread.notna().sum()),
               "missing_blocks": int(panel.spread.isna().sum())}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    rows.to_csv(OUT / "block_trades.csv", index=False)
    print(json.dumps({key: summary[key] for key in ("selected", "baseline", "excess_vs_baseline",
                                                "top_10pct_days_removed", "settled_2023")}, indent=2))


if __name__ == "__main__":
    main()
