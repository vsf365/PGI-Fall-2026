"""Decompose the exploratory XLU-relative return in the pinned equity study."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from research.equity_event_study.study import CURATED, NOTICES, PRICE_MANIFEST, ROOT, mean_ci, phase_and_sessions, sha256


def aggregate(frame: pd.DataFrame, column: str) -> dict:
    values = frame.groupby("event_id", sort=True)[column].mean().to_numpy(dtype=float)
    return {
        "outages": len(values),
        "mean_pct_points": float(values.mean()),
        "median_pct_points": float(np.median(values)),
        "bootstrap_95pct_ci_pct_points": mean_ci(values),
    }


def factor_placebo(
    factor: pd.DataFrame, daily: pd.DataFrame, sessions: pd.DatetimeIndex,
    banned: set[int], model: str, weekday: bool, draws: int = 20000,
) -> dict:
    rng = np.random.default_rng(20261214)
    baskets = []
    counts = []
    for _, group in factor.groupby("event_id", sort=True):
        event_day = pd.Timestamp(group.first_full_session.iloc[0])
        names = group.ticker.tolist()
        factors = ["XLU"] if model == "xlu" else ["SPY", "XLU"]
        candidates = [
            i for i, day in enumerate(sessions)
            if i > 0 and i not in banned and day.year == event_day.year
            and day.quarter == event_day.quarter
            and (not weekday or day.weekday() == event_day.weekday())
            and pd.notna(daily.iloc[i][names + factors]).all()
        ]
        if len(candidates) < 3:
            raise ValueError(f"Insufficient factor placebo days for {group.event_id.iloc[0]}")
        counts.append(len(candidates))
        outcomes = []
        for i in candidates:
            day = daily.iloc[i]
            residuals = []
            for row in group.itertuples(index=False):
                predicted = getattr(row, f"{model}_model_intercept_pct")
                for name in factors:
                    predicted += getattr(row, f"{model}_beta_{name.lower()}") * day[name]
                residuals.append(day[row.ticker] - predicted)
            outcomes.append(float(np.mean(residuals)))
        baskets.append(np.array(outcomes))
    null = np.zeros(draws)
    for candidates in baskets:
        null += rng.choice(candidates, size=draws) / len(baskets)
    observed = aggregate(factor, f"{model}_model_residual_pct_points")["mean_pct_points"]
    null_mean = float(null.mean())
    p = (1 + np.count_nonzero(np.abs(null - null_mean) >= abs(observed - null_mean))) / (draws + 1)
    return {
        "outages": len(baskets), "weekday_matched": weekday,
        "candidate_sessions_min": min(counts), "candidate_sessions_median": float(np.median(counts)),
        "observed_pct_points": observed, "null_mean_pct_points": null_mean,
        "null_95pct_interval_pct_points": [float(x) for x in np.quantile(null, [0.025, 0.975])],
        "two_sided_randomization_p": float(p), "draws": draws,
    }


def main() -> None:
    main_summary = json.loads((CURATED / "summary.json").read_text(encoding="utf-8"))
    events = pd.read_csv(CURATED / "issuer_event_returns.csv", dtype={"event_id": str})
    events = events.loc[events.ticker.ne("BRK.B")].copy()
    manifest = json.loads(PRICE_MANIFEST.read_text(encoding="utf-8"))
    price_path = ROOT / manifest["snapshot_path"]
    if sha256(price_path) != main_summary["price_snapshot_sha256"]:
        raise ValueError("Price vintage differs from primary study")
    prices = pd.read_csv(price_path, parse_dates=["date"])
    close = prices.pivot(index="date", columns="historical_symbol", values="adj_close")
    sessions = pd.DatetimeIndex(close.index)
    daily = close.pct_change(fill_method=None) * 100
    notices = pd.read_csv(NOTICES, dtype={"event_id": str})
    reviewed_path = ROOT / "research/reviewed_trips.json"
    reviewed = json.loads(reviewed_path.read_text(encoding="utf-8"))
    candidates = [row for period in reviewed.values() for row in period["candidates"]]
    universe = {
        "source": str(reviewed_path.relative_to(ROOT)).replace("\\", "/"),
        "source_sha256": sha256(reviewed_path),
        "candidate_count": len(candidates),
        "eligible_count": sum(bool(row["eligible"]) for row in candidates),
        "excluded_by_reason": dict(sorted(Counter(
            row["exclusion"] for row in candidates if not row["eligible"]
        ).items())),
        "by_period": {
            name: {"candidates": len(value["candidates"]),
                   "eligible": sum(bool(row["eligible"]) for row in value["candidates"])}
            for name, value in reviewed.items()
        },
    }
    banned = set()
    for notice in notices.itertuples(index=False):
        _, _, full = phase_and_sessions(pd.Timestamp(notice.notification_utc), sessions)
        banned.update(range(max(1, full - 5), min(len(sessions), full + 6)))

    # Fit each security's normal daily stock/sector relationship entirely
    # before its outage, leaving five sessions between fit and event.
    records = []
    for row in events.itertuples(index=False):
        event_day = pd.Timestamp(row.first_full_session)
        pos = int(sessions.get_loc(event_day))
        candidates = [
            i for i in range(max(1, pos - 125), pos - 5)
            if i not in banned and pd.notna(daily.iloc[i][[row.ticker, "SPY", "XLU"]]).all()
        ]
        if len(candidates) < 40:
            raise ValueError(f"Insufficient pre-event training days for {row.event_id}, {row.ticker}: {len(candidates)}")
        train = daily.iloc[candidates]
        actual = float(daily.iloc[pos][row.ticker])
        record = {"event_id": row.event_id, "ticker": row.ticker, "first_full_session": row.first_full_session,
                  "training_sessions": len(candidates), "raw_stock_return_pct": actual,
                  "raw_spy_return_pct": float(daily.iloc[pos]["SPY"]),
                  "raw_xlu_return_pct": float(daily.iloc[pos]["XLU"]),
                  "xlu_relative_pct_points": row.full_1d_abnormal_xlu_pct,
                  "spy_relative_pct_points": row.full_1d_abnormal_spy_pct}
        for name, factors in (("xlu", ["XLU"]), ("spy_xlu", ["SPY", "XLU"])):
            x = np.column_stack([np.ones(len(train)), train[factors].to_numpy(dtype=float)])
            y = train[row.ticker].to_numpy(dtype=float)
            coefficients = np.linalg.lstsq(x, y, rcond=None)[0]
            observed_factors = np.array([1, *daily.iloc[pos][factors].to_numpy(dtype=float)])
            record[f"{name}_model_expected_pct"] = float(observed_factors @ coefficients)
            record[f"{name}_model_residual_pct_points"] = actual - record[f"{name}_model_expected_pct"]
            record[f"{name}_model_intercept_pct"] = float(coefficients[0])
            for factor, beta in zip(factors, coefficients[1:]):
                record[f"{name}_beta_{factor.lower()}"] = float(beta)
        records.append(record)
    factor = pd.DataFrame(records)
    factor.to_csv(CURATED / "xlu_event_diagnostics.csv", index=False)

    cols = ["full_1d_stock_pct", "full_1d_spy_pct", "full_1d_xlu_pct",
            "full_1d_abnormal_spy_pct", "full_1d_abnormal_xlu_pct",
            "prior_1d_abnormal_xlu_pct", "aligned_1d_abnormal_xlu_pct", "next_1d_abnormal_xlu_pct"]
    output = {
        "price_snapshot_sha256": manifest["sha256"],
        "events_sha256": sha256(CURATED / "issuer_event_returns.csv"),
        "outages": int(events.event_id.nunique()),
        "issuer_observations": len(events),
        "trip_universe_census": universe,
        "event_equal_decomposition": {c: aggregate(events, c) for c in cols},
        "by_ticker": {
            t: {"spy": aggregate(g, "full_1d_abnormal_spy_pct"),
                "xlu": aggregate(g, "full_1d_abnormal_xlu_pct")}
            for t, g in events.groupby("ticker", sort=True)
        },
        "by_year": {
            str(year): aggregate(group, "full_1d_abnormal_xlu_pct")
            for year, group in events.groupby(events.first_full_session.str[:4])
        },
        "by_receipt_phase": {
            phase: aggregate(group, "full_1d_abnormal_xlu_pct")
            for phase, group in events.groupby("receipt_phase")
        },
        "factor_models": {
            name: aggregate(factor, f"{name}_model_residual_pct_points")
            for name in ("xlu", "spy_xlu")
        },
        "factor_placebos": {
            f"{model}_{'weekday' if weekday else 'quarter'}": factor_placebo(
                factor, daily, sessions, banned, model, weekday
            )
            for model in ("xlu", "spy_xlu") for weekday in (False, True)
        },
        "excluding_after_close": aggregate(
            events.loc[events.receipt_phase.ne("after_close")], "full_1d_abnormal_xlu_pct"
        ),
        "mean_pre_event_xlu_beta": float(factor.xlu_beta_xlu.mean()),
        "training_sessions_min": int(factor.training_sessions.min()),
        "training_sessions_median": float(factor.training_sessions.median()),
    }
    by_event = events.groupby("event_id", sort=True).agg(
        date=("first_full_session", "first"), tickers=("ticker", lambda s: ";".join(sorted(s))),
        abnormal_xlu=("full_1d_abnormal_xlu_pct", "mean"),
        abnormal_spy=("full_1d_abnormal_spy_pct", "mean"),
        xlu_return=("full_1d_xlu_pct", "first"),
    ).reset_index()
    by_event["positive_contribution_share_of_total"] = by_event.abnormal_xlu / by_event.abnormal_xlu.sum()
    by_event.sort_values("abnormal_xlu", ascending=False).to_csv(CURATED / "xlu_outage_ranking.csv", index=False)
    vals = by_event.abnormal_xlu.to_numpy(dtype=float)
    loo = (vals.sum() - vals) / (len(vals) - 1)
    output["leave_one_out_xlu_mean_range"] = [float(loo.min()), float(loo.max())]
    output["top_positive_outages"] = by_event.nlargest(5, "abnormal_xlu")[
        ["event_id", "date", "tickers", "abnormal_xlu", "abnormal_spy", "xlu_return"]
    ].to_dict("records")
    output["top_negative_outages"] = by_event.nsmallest(5, "abnormal_xlu")[
        ["event_id", "date", "tickers", "abnormal_xlu", "abnormal_spy", "xlu_return"]
    ].to_dict("records")
    (CURATED / "xlu_diagnostics.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
