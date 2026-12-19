"""Long-only equity rotation using already published PJM day-ahead prices."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "output"
ONE_WAY_BPS = 10
RULES = {"high_surprise_15": ("surprise", 15, 1),
         "high_surprise_25": ("surprise", 25, 1),
         "low_surprise_15": ("surprise", -15, -1),
         "low_surprise_25": ("surprise", -25, -1),
         "high_level_75": ("da_peak", 75, 1)}


def load_power() -> tuple[pd.DataFrame, dict]:
    paths = sorted((ROOT / "data/curated/pilot").glob("*-backfill-final/panel.csv"))
    if len(paths) != 2:
        raise FileNotFoundError("Need both pinned PJM pilot panels")
    files = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    raw = pd.concat([pd.read_csv(p, usecols=["delivery_date", "local_hour", "da_archive_lmp", "da_conflict"])
                     for p in paths], ignore_index=True)
    extension_manifest = json.loads((ROOT / "data/manifests/power_equity_pjm.json").read_text())
    extension_path = ROOT / extension_manifest["curated_path"]
    if hashlib.sha256(extension_path.read_bytes()).hexdigest() != extension_manifest["curated_sha256"]:
        raise ValueError("PJM extension snapshot hash mismatch")
    extension = pd.read_csv(extension_path)
    extension = extension.rename(columns={"local_date": "delivery_date", "total_lmp_da": "da_archive_lmp"})
    extension["da_conflict"] = False
    raw = pd.concat([raw, extension[raw.columns]], ignore_index=True)
    files[extension_manifest["curated_path"]] = extension_manifest["curated_sha256"]
    peak = raw[raw.local_hour.between(12, 17) & ~raw.da_conflict]
    daily = peak.groupby("delivery_date").da_archive_lmp.agg(["mean", "count"])
    daily.index = pd.to_datetime(daily.index)
    daily = daily.asfreq("D")
    daily["da_peak"] = daily["mean"].where(daily["count"].eq(6))
    daily["baseline"] = daily.da_peak.shift(1).rolling(28, min_periods=21).median()
    daily["surprise"] = daily.da_peak - daily.baseline
    return daily[["da_peak", "baseline", "surprise"]], files


def load_equities() -> tuple[pd.DataFrame, dict]:
    manifest = json.loads((ROOT / "data/manifests/momentum_equities.json").read_text())
    snapshot = ROOT / manifest["snapshot_path"]
    if hashlib.sha256(snapshot.read_bytes()).hexdigest() != manifest["sha256"]:
        raise ValueError("Equity price snapshot hash mismatch")
    bars = pd.read_csv(snapshot, parse_dates=["date"])
    opens = bars.pivot(index="date", columns="symbol", values="adj_open").sort_index()
    if opens[["PEG", "CEG", "SPY", "XLU"]].dropna(how="all").empty:
        raise ValueError("Missing equity bars")
    return opens, manifest


def setup() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    power, sources = load_power()
    opens, equity_manifest = load_equities()
    # The dated PEG relationship in the reviewed equity map starts 2018-03-01.
    sessions = opens.index[(opens.index >= "2018-03-01") & (opens.index <= "2026-12-02")]
    frame = power.reindex(sessions).copy()
    frame.index.name = "entry_open_date"
    frame["PEG"] = opens.PEG.reindex(sessions)
    frame["XLU"] = opens.XLU.reindex(sessions)
    frame["SPY"] = opens.SPY.reindex(sessions)
    frame["CEG"] = opens.CEG.reindex(sessions)
    # Exit is the next exchange session, not the next calendar day.
    for symbol in ("PEG", "XLU", "SPY", "CEG"):
        future = opens[symbol].shift(-1).reindex(sessions)
        frame[f"{symbol}_r1"] = future.to_numpy() / frame[symbol].to_numpy() - 1
        for horizon in (5, 20):
            future = opens[symbol].shift(-horizon).reindex(sessions)
            frame[f"{symbol}_r{horizon}"] = future.to_numpy() / frame[symbol].to_numpy() - 1
    frame = frame[frame[["PEG_r1", "XLU_r1", "SPY_r1", "surprise"]].notna().all(axis=1)]
    return frame, opens, {"pjm_panel_sha256": sources,
                          "equity_snapshot_sha256": equity_manifest["sha256"],
                          "equity_retrieved_at_utc": equity_manifest["retrieved_at_utc"]}


def signal(frame: pd.DataFrame, rule: str) -> pd.Series:
    field, threshold, direction = RULES[rule]
    return frame[field].ge(threshold) if direction == 1 else frame[field].le(threshold)


def backtest(frame: pd.DataFrame, rule: str, fee_bps: float = ONE_WAY_BPS,
             stock: str = "PEG") -> pd.DataFrame:
    pick = signal(frame, rule)
    asset = np.where(pick, stock, "XLU")
    previous = pd.Series(asset, index=frame.index).shift(1)
    # First entry buys one asset; a switch sells one and buys one.
    traded_notional = np.where(previous.isna(), 1, np.where(previous.to_numpy() == asset, 0, 2))
    gross = np.where(pick, frame[f"{stock}_r1"], frame.XLU_r1)
    cost = fee_bps / 10000 * traded_notional
    result = frame[["da_peak", "baseline", "surprise", "PEG_r1", "XLU_r1", "SPY_r1"]].copy()
    result["rule"] = rule
    result["stock_symbol"] = stock
    result["stock_r1"] = frame[f"{stock}_r1"]
    result["asset"] = asset
    result["traded_notional"] = traded_notional
    result["gross_return"] = gross
    result["net_return"] = (1 - cost) * (1 + gross) - 1
    result["excess_xlu"] = result.net_return - result.XLU_r1
    return result


def mean_test(series: pd.Series, lags: int = 5) -> dict:
    values = series.dropna().to_numpy(float)
    if len(values) < 3:
        return {"n": len(values)}
    fit = sm.OLS(values, np.ones((len(values), 1))).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return {"n": len(values), "mean_pct": float(100 * values.mean()),
            "hac_p_two_sided": float(fit.pvalues[0]),
            "hac_95_ci_pct": [float(100 * x) for x in fit.conf_int()[0]]}


def performance(rows: pd.DataFrame) -> dict:
    ret = rows.net_return.to_numpy(float)
    total = float(np.prod(1 + ret))
    return {"sessions": len(rows), "signal_days": int(rows.asset.ne("XLU").sum()),
            "switches": int(rows.traded_notional.eq(2).sum()),
            "total_return_pct": 100 * (total - 1),
            "cagr_pct": 100 * (total ** (252 / len(rows)) - 1),
            "excess_xlu": mean_test(rows.excess_xlu),
            "xlu_cagr_pct": 100 * (float(np.prod(1 + rows.XLU_r1)) ** (252 / len(rows)) - 1),
            "stock_cagr_pct": 100 * (float(np.prod(1 + rows.stock_r1)) ** (252 / len(rows)) - 1)}


def conditional_checks(frame: pd.DataFrame, rule: str, symbol: str) -> dict:
    selected = frame.loc[signal(frame, rule)]
    result = {}
    for horizon in (1, 5, 20):
        excess = selected[f"{symbol}_r{horizon}"] - selected[f"XLU_r{horizon}"]
        values = excess.dropna()
        # Overlapping forward windows and clustered signals invalidate a naive
        # per-observation p-value. Keep these as descriptive diagnostics.
        result[str(horizon)] = {"n": len(values),
                                "mean_excess_pct": float(100 * values.mean()) if len(values) else None,
                                "median_excess_pct": float(100 * values.median()) if len(values) else None}
    return result


def main() -> None:
    OUT.mkdir(exist_ok=True)
    frame, _, provenance = setup()
    # Exclude the Dec 30, 2022 entry: its exit is the Jan 3, 2023 open,
    # so that outcome was unavailable when the validation rule was fixed.
    periods = {"development": ("2018-03-01", "2022-12-30"),
               "validation": ("2023-01-01", "2024-01-01"),
               "later": ("2024-01-01", "2026-12-03")}
    tables = {(period, rule): backtest(frame[(frame.index >= start) & (frame.index < end)], rule)
              for period, (start, end) in periods.items() for rule in RULES}
    results = {period: {rule: performance(tables[(period, rule)]) for rule in RULES}
               for period in periods}
    # Fix the choice from development alone, using net mean excess over XLU.
    selected = max(RULES, key=lambda r: results["development"][r]["excess_xlu"]["mean_pct"])
    val = tables[("validation", selected)]
    ranked = val.excess_xlu.sort_values(ascending=False)
    n_remove = int(np.ceil(.1 * len(ranked)))
    damaged = ranked.iloc[n_remove:]
    active = val.loc[val.asset.eq("PEG"), "excess_xlu"].sort_values(ascending=False)
    active_removed = max(1, int(np.ceil(.1 * len(active))))
    val_frame = frame[frame.index.year == 2023]
    ceg_frame = val_frame[val_frame.CEG_r1.notna()]
    later_frame = frame[frame.index.year >= 2024]
    later = tables[("later", selected)]
    ceg_2023 = backtest(val_frame[val_frame.CEG_r1.notna()], selected, stock="CEG")
    ceg_later = backtest(later_frame[later_frame.CEG_r1.notna()], selected, stock="CEG")
    ceg_active = ceg_later.loc[ceg_later.asset.eq("CEG"), "excess_xlu"].sort_values(ascending=False)
    ceg_remove = max(1, int(np.ceil(.1 * len(ceg_active))))
    summary = {"selected": selected, "rules": results, "provenance": provenance,
               "validation_top_10pct_excess_days_removed": {"removed": n_remove,
                   "remaining_mean_excess_pct": float(100 * damaged.mean()),
                   "remaining_total_excess_pct": float(100 * damaged.sum())},
               "validation_top_10pct_signal_days_removed": {"removed": active_removed,
                   "remaining_signal_days": len(active) - active_removed,
                   "remaining_mean_excess_pct": float(100 * active.iloc[active_removed:].mean())},
               "validation_fee_sensitivity": {
                   str(fee): performance(backtest(val_frame, selected, fee))
                   for fee in (0, 10, 25, 50)},
               "validation_peg_signal_forward_excess": conditional_checks(val_frame, selected, "PEG"),
               "validation_ceg_signal_forward_excess": conditional_checks(ceg_frame, selected, "CEG"),
               "validation_yearly_signal_days": int(signal(val_frame, selected).sum()),
               "later": results["later"],
               "later_selected_by_year": {str(year): performance(later[later.index.year == year])
                                          for year in (2024, 2025, 2026)},
               "later_ceg_signal_forward_excess": conditional_checks(
                   later_frame[later_frame.CEG_r1.notna()], selected, "CEG"),
               "exploratory_ceg_rotation": {"validation": performance(ceg_2023),
                                            "later": performance(ceg_later),
                                            "later_signal_top_10pct_removed": {
                                                "removed": ceg_remove,
                                                "removed_dates": ceg_active.head(ceg_remove).index.strftime("%Y-%m-%d").tolist(),
                                                "remaining_signal_days": len(ceg_active) - ceg_remove,
                                                "remaining_mean_excess_pct": float(100 * ceg_active.iloc[ceg_remove:].mean())},
                                            "later_fee_sensitivity": {
                                                str(fee): performance(backtest(later_frame, selected, fee, stock="CEG"))
                                                for fee in (0, 10, 25, 50)}},
               "later_selected_top_10pct_excess_days_removed": {
                   "removed": int(np.ceil(.1 * len(later))),
                   "remaining_mean_excess_pct": float(100 * later.excess_xlu.sort_values(ascending=False)
                                                      .iloc[int(np.ceil(.1 * len(later))) :].mean())}}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    pd.concat([part.assign(period=period) for (period, _), part in tables.items()]).reset_index().to_csv(
        OUT / "daily_decisions.csv", index=False)
    print(json.dumps({"selected": selected,
                      "development": results["development"][selected],
                      "validation": results["validation"][selected],
                      "later": results["later"][selected],
                      "damage": summary["validation_top_10pct_excess_days_removed"]}, indent=2))


if __name__ == "__main__":
    main()
