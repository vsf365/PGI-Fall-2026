"""Adversarial checks for the strategy selected on development data only."""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

from .study import (HERE, OUT, ROOT, backtest, calendar, circular_bootstrap,
                    eligible_scores, hac_mean, load_data, summarize)


def factor_regression(strategy: pd.DataFrame) -> dict:
    manifest = json.loads((ROOT / "data/manifests/momentum_factors.json").read_text(encoding="utf-8"))
    source = ROOT / manifest["curated_path"]
    if hashlib.sha256(source.read_bytes()).hexdigest() != manifest["curated_sha256"]:
        raise ValueError("Factor file hash mismatch")
    factors = pd.read_csv(source)
    merged = strategy.merge(factors, on="month", how="inner", validate="one_to_one")
    y = merged.net_return - merged.rf
    models = {
        "ff3_plus_mom": ["mkt_rf", "smb", "hml", "mom"],
        "sector_plus_mom": ["xlu_excess", "mom"],
    }
    merged["xlu_excess"] = merged.xlu_return - merged.rf
    output = {"months": len(merged), "first_month": merged.month.iloc[0],
              "last_month": merged.month.iloc[-1], "models": {}}
    for name, columns in models.items():
        fit = sm.OLS(y, sm.add_constant(merged[columns])).fit(
            cov_type="HAC", cov_kwds={"maxlags": 3})
        ci = fit.conf_int().loc["const"]
        output["models"][name] = {
            "annualized_alpha": float(fit.params["const"] * 12),
            "annualized_alpha_95pct_ci": [float(ci.iloc[0] * 12), float(ci.iloc[1] * 12)],
            "alpha_two_sided_p": float(fit.pvalues["const"]),
            "betas": {column: float(fit.params[column]) for column in columns},
            "r_squared": float(fit.rsquared),
        }
    return output


def familywise_p(returns: pd.DataFrame, benchmark: str, draws: int = 20000) -> dict:
    wide = returns.pivot(index="month", columns="strategy", values=f"minus_{benchmark}")
    wide = wide.drop(columns="equal_weight_basket")
    values = wide.to_numpy(float)
    observed = values.mean(axis=0)
    centered = values - observed
    rng = np.random.default_rng(20261218)
    n, candidates = values.shape
    starts = rng.integers(0, n, size=(draws, int(np.ceil(n / 3))))
    indices = ((starts[:, :, None] + np.arange(3)) % n).reshape(draws, -1)[:, :n]
    null_max = centered[indices].mean(axis=1).max(axis=1)
    return {"candidate_count": candidates,
            "best_observed_annualized_mean": float(observed.max() * 12),
            "best_rule": wide.columns[int(np.argmax(observed))],
            "one_sided_familywise_p": float((1 + (null_max >= observed.max()).sum()) / (draws + 1))}


def random_rank_placebo(config: dict, periods: list[str], first_open: pd.DataFrame,
                        month_close: pd.DataFrame, rule: dict, symbols: list[str],
                        observed_cagr: float, runs: int = 2000) -> dict:
    months = [(i, periods[i]) for i in range(1, len(periods) - 1)
              if config["validation_first_month"] <= periods[i] <= config["validation_last_month"]]
    inputs = []
    for i, month in months:
        eligible = list(eligible_scores(periods, i, rule, first_open, month_close, symbols).index)
        if len(eligible) < rule["holdings"]:
            raise ValueError(f"Too few random-rank alternatives in {month}")
        returns = (first_open.loc[periods[i + 1], eligible] /
                   first_open.loc[month, eligible] - 1).astype(float)
        if not np.isfinite(returns).all():
            raise ValueError(f"Random-rank alternative delists in {month}")
        inputs.append((eligible, returns.to_dict()))
    rng = np.random.default_rng(20261218)
    outcomes = []
    for _ in range(runs):
        current: dict[str, float] = {}
        wealth = 1.0
        for eligible, returns in inputs:
            chosen = rng.choice(eligible, size=rule["holdings"], replace=False)
            target = {name: 1 / len(chosen) for name in chosen}
            traded = sum(abs(target.get(name, 0) - current.get(name, 0)) for name in set(target) | set(current))
            cost = config["base_one_way_cost_bps"] / 10000 * traded
            gross = sum(weight * returns[name] for name, weight in target.items())
            wealth *= (1 - cost) * (1 + gross)
            current = {name: weight * (1 + returns[name]) / (1 + gross)
                       for name, weight in target.items()}
        outcomes.append(wealth ** (12 / len(months)) - 1)
    values = np.array(outcomes)
    return {"runs": runs, "random_median_cagr": float(np.median(values)),
            "random_95pct_cagr_interval": [float(x) for x in np.quantile(values, [0.025, 0.975])],
            "fraction_random_at_least_observed": float((1 + (values >= observed_cagr).sum()) / (runs + 1))}


def main() -> None:
    config, opens, closes, manifest = load_data()
    periods, first_open, month_close = calendar(opens, closes)
    base_summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    selected = base_summary["selected_on_development"]
    rule = next(r for r in config["candidates"] if r["name"] == selected)
    all_rows = pd.read_csv(OUT / "monthly_returns.csv", keep_default_na=False)
    validation = all_rows.loc[all_rows.period.eq("validation")].copy()
    chosen = validation.loc[validation.strategy.eq(selected)].copy()
    if len(chosen) != 35 or chosen.month.iloc[0] != "2024-01":
        raise ValueError("Holdout changed")

    top_count = int(np.ceil(len(chosen) * 0.10))
    top_months = chosen.nlargest(top_count, "net_return").sort_values("month")
    remaining = chosen.drop(index=top_months.index)
    zeroed = chosen.net_return.copy()
    zeroed.loc[top_months.index] = 0.0
    top_decile_removed = {
        "unit": "monthly holding periods, ranked by selected strategy net return",
        "removed_count": top_count,
        "removed_months": [
            {"month": row.month, "net_return": float(row.net_return), "holdings": row.holdings}
            for row in top_months.itertuples(index=False)
        ],
        "remaining_months_strategy_cagr": summarize(remaining)["cagr"],
        "remaining_months_basket_cagr": float(np.prod(1 + remaining.equal_weight_return) ** (12 / len(remaining)) - 1),
        "remaining_months_xlu_cagr": float(np.prod(1 + remaining.xlu_return) ** (12 / len(remaining)) - 1),
        "full_period_cagr_with_removed_months_zeroed": float(np.prod(1 + zeroed) ** (12 / len(zeroed)) - 1),
    }

    year_rows = []
    for year, frame in chosen.groupby(chosen.month.str.slice(0, 4)):
        year_rows.append({"year": year, "months": len(frame),
                          "strategy_compound": float(np.prod(1 + frame.net_return) - 1),
                          "minus_xlu_annualized_mean": float(frame.minus_xlu.mean() * 12),
                          "minus_equal_weight_annualized_mean": float(frame.minus_equal_weight.mean() * 12)})
    weights = Counter()
    contributions = defaultdict(float)
    for row in chosen.itertuples(index=False):
        names = row.holdings.split(";")
        for name in names:
            weights[name] += 1
            next_month = periods[periods.index(row.month) + 1]
            contributions[name] += float((first_open.loc[next_month, name] /
                                          first_open.loc[row.month, name] - 1) / len(names))

    exclusions = {}
    for excluded in ("CEG", "VST", "TLNE", "CEG,VST", "CEG,VST,TLNE"):
        available = [name for name in config["symbols"] if name not in excluded.split(",")]
        result = backtest(config, periods, first_open, month_close, rule, available,
                          config["base_one_way_cost_bps"])
        result = result.loc[result.period.eq("validation")]
        basket = backtest(config, periods, first_open, month_close, None, available,
                          config["base_one_way_cost_bps"])
        basket = basket.loc[basket.period.eq("validation")].set_index("month")
        diff = result.net_return.to_numpy(float) - basket.loc[result.month, "net_return"].to_numpy(float)
        exclusions[excluded] = {"cagr": summarize(result)["cagr"],
                                "annualized_mean_vs_restricted_equal_weight": float(diff.mean() * 12),
                                "annualized_mean_vs_xlu": float((result.net_return - result.xlu_return).mean() * 12),
                                "hac_p_vs_restricted_equal_weight": hac_mean(diff)["two_sided_p"]}

    cost_cases = {}
    for bps in (0, 10, 25, 50, 100):
        result = backtest(config, periods, first_open, month_close, rule,
                          config["symbols"], bps)
        result = result.loc[result.period.eq("validation")]
        cost_cases[str(bps)] = {"cagr": summarize(result)["cagr"],
                                "annualized_mean_vs_xlu": float((result.net_return - result.xlu_return).mean() * 12)}
    no_year = {}
    for year in ("2024", "2025", "2026"):
        remaining = chosen.loc[~chosen.month.str.startswith(year)]
        no_year[year] = {"months": len(remaining),
                         "annualized_mean_vs_equal_weight": float(remaining.minus_equal_weight.mean() * 12),
                         "annualized_mean_vs_xlu": float(remaining.minus_xlu.mean() * 12)}
    post_release = {}
    for start in ("2024-10", "2025-01"):
        frame = chosen.loc[chosen.month.ge(start)]
        post_release[start] = {"months": len(frame), "cagr": summarize(frame)["cagr"],
                               "vs_equal_weight": hac_mean(frame.minus_equal_weight.to_numpy(float)),
                               "vs_xlu": hac_mean(frame.minus_xlu.to_numpy(float))}
    output = {
        "selected_rule": selected, "price_sha256": manifest["sha256"],
        "holdout_years": year_rows,
        "holding_month_counts": dict(sorted(weights.items())),
        "sum_arithmetic_gross_contribution_by_name": dict(sorted(contributions.items())),
        "positive_vs_equal_weight_months": int(chosen.minus_equal_weight.gt(0).sum()),
        "top_decile_removed": top_decile_removed,
        "exclusions": exclusions, "cost_bps_sensitivity": cost_cases,
        "leave_one_calendar_year_out": no_year,
        "after_2023_eia_data_release": post_release,
        "random_rank_placebo": random_rank_placebo(config, periods, first_open, month_close, rule,
                                                    config["symbols"], summarize(chosen)["cagr"]),
        "familywise_vs_equal_weight": familywise_p(validation, "equal_weight"),
        "familywise_vs_xlu": familywise_p(validation, "xlu"),
        "factor_regression": factor_regression(chosen),
        "limitations": "Selected basket is retrospective, adjusted price vintage is later, and factor calendar-month returns differ slightly from first-open strategy months.",
    }
    (OUT / "damage.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
