"""Monthly owner-stock momentum with a frozen later-period holdout.

The five rules, universe, split, and base cost are fixed in config.json.
Signals use only prior month-end adjusted closes; fills use the next month's
first adjusted open. Do not use this as an NRC outage-publication backtest.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
MANIFEST = ROOT / "data/manifests/momentum_equities.json"
OUT = HERE / "output"
SEED = 20261218


def load_data() -> tuple[dict, pd.DataFrame, pd.DataFrame, dict]:
    config_bytes = (HERE / "config.json").read_bytes()
    config = json.loads(config_bytes)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if hashlib.sha256(config_bytes).hexdigest() != manifest["config_sha256"]:
        raise ValueError("Momentum config differs from price download")
    snapshot = ROOT / manifest["snapshot_path"]
    if hashlib.sha256(snapshot.read_bytes()).hexdigest() != manifest["sha256"]:
        raise ValueError("Momentum price snapshot hash mismatch")
    bars = pd.read_csv(snapshot, parse_dates=["date"])
    if bars.duplicated(["date", "symbol"]).any():
        raise ValueError("Duplicate price session")
    opens = bars.pivot(index="date", columns="symbol", values="adj_open").sort_index()
    closes = bars.pivot(index="date", columns="symbol", values="adj_close").sort_index()
    if opens[config["benchmarks"]].isna().any().any():
        raise ValueError("Benchmark session gap")
    return config, opens, closes, manifest


def calendar(opens: pd.DataFrame, closes: pd.DataFrame) -> tuple[list[str], pd.DataFrame, pd.DataFrame]:
    sessions = opens.SPY.dropna().index
    groups = pd.Series(sessions, index=sessions).groupby(sessions.to_period("M"))
    periods = [str(period) for period in groups.groups]
    first_dates = [groups.get_group(pd.Period(period)).iloc[0] for period in periods]
    last_dates = [groups.get_group(pd.Period(period)).iloc[-1] for period in periods]
    first_open = opens.loc[first_dates].set_axis(periods)
    month_close = closes.loc[last_dates].set_axis(periods)
    return periods, first_open, month_close


def eligible_scores(periods: list[str], i: int, rule: dict,
                    first_open: pd.DataFrame, month_close: pd.DataFrame,
                    symbols: list[str]) -> pd.Series:
    signal_i = i - 1
    end_i = signal_i - rule["skip_months"]
    start_i = signal_i - rule["lookback_months"]
    if start_i < 0:
        return pd.Series(dtype=float)
    end = month_close.loc[periods[end_i], symbols]
    start = month_close.loc[periods[start_i], symbols]
    entry = first_open.loc[periods[i], symbols]
    score = (end / start - 1).replace([np.inf, -np.inf], np.nan)
    return score.where(start.gt(0) & end.gt(0) & entry.gt(0)).dropna()


def target_weights(periods: list[str], i: int, rule: dict | None,
                   first_open: pd.DataFrame, month_close: pd.DataFrame,
                   symbols: list[str]) -> dict[str, float]:
    if rule is None:
        signal = month_close.loc[periods[i - 1], symbols]
        entry = first_open.loc[periods[i], symbols]
        names = sorted(signal.index[(signal.gt(0) & entry.gt(0)).to_numpy()])
    else:
        score = eligible_scores(periods, i, rule, first_open, month_close, symbols)
        names = sorted(score.index, key=lambda name: (-score[name], name))[:rule["holdings"]]
    if not names:
        return {"SPY": 1.0}
    return {name: 1 / len(names) for name in names}


def backtest(config: dict, periods: list[str], first_open: pd.DataFrame,
             month_close: pd.DataFrame, rule: dict | None, symbols: list[str],
             cost_bps: float) -> pd.DataFrame:
    current: dict[str, float] = {}
    results = []
    for i in range(1, len(periods) - 1):
        month = periods[i]
        if month < config["development_first_month"] or month > config["validation_last_month"]:
            continue
        target = target_weights(periods, i, rule, first_open, month_close, symbols)
        traded = sum(abs(target.get(name, 0) - current.get(name, 0)) for name in set(target) | set(current))
        cost = cost_bps / 10000 * traded
        asset_returns = {}
        for name in target:
            entry = first_open.loc[month, name]
            exit_price = first_open.loc[periods[i + 1], name]
            if not np.isfinite(entry) or not np.isfinite(exit_price) or entry <= 0 or exit_price <= 0:
                raise ValueError(f"Missing open-to-open exit for {name} in {month}; delisting needs explicit treatment")
            asset_returns[name] = float(exit_price / entry - 1)
        gross = sum(weight * asset_returns[name] for name, weight in target.items())
        net = (1 - cost) * (1 + gross) - 1
        current = {name: weight * (1 + asset_returns[name]) / (1 + gross)
                   for name, weight in target.items()}
        spy = float(first_open.loc[periods[i + 1], "SPY"] / first_open.loc[month, "SPY"] - 1)
        xlu = float(first_open.loc[periods[i + 1], "XLU"] / first_open.loc[month, "XLU"] - 1)
        results.append({
            "month": month, "strategy": "equal_weight_basket" if rule is None else rule["name"],
            "gross_return": gross, "net_return": net, "traded_notional": traded,
            "cost_fraction": cost, "holdings": ";".join(sorted(target)),
            "n_holdings": len(target), "spy_return": spy, "xlu_return": xlu,
            "period": "development" if month < config["validation_first_month"] else "validation",
        })
    return pd.DataFrame(results)


def hac_mean(values: np.ndarray, lags: int = 3) -> dict:
    if np.all(values == 0):
        return {"monthly_mean": 0.0, "annualized_arithmetic_mean": 0.0,
                "t_stat": 0.0, "two_sided_p": 1.0,
                "annualized_95pct_ci": [0.0, 0.0]}
    fit = sm.OLS(values, np.ones((len(values), 1))).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return {"monthly_mean": float(fit.params[0]), "annualized_arithmetic_mean": float(fit.params[0] * 12),
            "t_stat": float(fit.tvalues[0]), "two_sided_p": float(fit.pvalues[0]),
            "annualized_95pct_ci": [float(x * 12) for x in fit.conf_int()[0]]}


def circular_bootstrap(values: np.ndarray, draws: int = 10000, block: int = 3) -> dict:
    rng = np.random.default_rng(SEED)
    n = len(values)
    steps = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(draws, steps))
    offsets = np.arange(block)
    indices = ((starts[:, :, None] + offsets) % n).reshape(draws, -1)[:, :n]
    means = values[indices].mean(axis=1)
    centered = values - values.mean()
    null_means = centered[indices].mean(axis=1)
    return {"annualized_95pct_ci": [float(x * 12) for x in np.quantile(means, [0.025, 0.975])],
            "two_sided_null_p": float((1 + np.sum(abs(null_means) >= abs(values.mean()))) / (draws + 1))}


def summarize(frame: pd.DataFrame) -> dict:
    values = frame.net_return.to_numpy(float)
    equity = np.r_[1.0, np.cumprod(1 + values)]
    return {"months": len(values), "cagr": float(equity[-1] ** (12 / len(values)) - 1),
            "annualized_volatility": float(values.std(ddof=1) * np.sqrt(12)),
            "max_drawdown": float((equity / np.maximum.accumulate(equity) - 1).min()),
            "average_monthly_traded_notional": float(frame.traded_notional.mean()),
            "distinct_holdings": sorted(set(";".join(frame.holdings).split(";")))}


def main() -> None:
    config, opens, closes, manifest = load_data()
    periods, first_open, month_close = calendar(opens, closes)
    symbols = config["symbols"]
    rule_frames = {r["name"]: backtest(config, periods, first_open, month_close, r, symbols,
                                       config["base_one_way_cost_bps"]) for r in config["candidates"]}
    basket = backtest(config, periods, first_open, month_close, None, symbols,
                      config["base_one_way_cost_bps"])
    if len(basket.query("period == 'development'")) != 72 or len(basket.query("period == 'validation'")) != 35:
        raise ValueError("Unexpected development/validation months")
    basket_returns = basket.set_index("month").net_return
    all_rows = pd.concat([basket, *rule_frames.values()], ignore_index=True)
    all_rows["equal_weight_return"] = all_rows.month.map(basket_returns)
    all_rows["minus_xlu"] = all_rows.net_return - all_rows.xlu_return
    all_rows["minus_spy"] = all_rows.net_return - all_rows.spy_return
    all_rows["minus_equal_weight"] = all_rows.net_return - all_rows.equal_weight_return
    OUT.mkdir(parents=True, exist_ok=True)
    all_rows.to_csv(OUT / "monthly_returns.csv", index=False)
    development = all_rows.query("period == 'development' and strategy != 'equal_weight_basket'")
    dev_means = development.groupby("strategy").minus_equal_weight.mean().to_dict()
    selected = max(dev_means, key=lambda name: (dev_means[name], name))
    summary = {"design": "five fixed candidate rules; development selection before validation; first-open fills",
               "price_sha256": manifest["sha256"], "config_sha256": manifest["config_sha256"],
               "selected_on_development": selected, "development_mean_monthly_vs_equal_weight": dev_means,
               "groups": {}}
    for period in ("development", "validation"):
        summary["groups"][period] = {}
        for name, frame in all_rows.loc[all_rows.period.eq(period)].groupby("strategy"):
            stats = summarize(frame)
            for benchmark in ("xlu", "spy", "equal_weight"):
                diff = frame[f"minus_{benchmark}"].to_numpy(float)
                stats[f"vs_{benchmark}"] = {**hac_mean(diff), **{f"bootstrap_{k}": v for k, v in circular_bootstrap(diff).items()}}
            summary["groups"][period][name] = stats
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"selected": selected, "development_months": 72,
                      "validation_months": 35,
                      "validation": {k: {"cagr": round(v["cagr"], 4),
                                         "vs_xlu_annualized_mean": round(v["vs_xlu"]["annualized_arithmetic_mean"], 4),
                                         "vs_equal_weight_annualized_mean": round(v["vs_equal_weight"]["annualized_arithmetic_mean"], 4)}
                                     for k, v in summary["groups"]["validation"].items()}}, indent=2))


if __name__ == "__main__":
    main()
