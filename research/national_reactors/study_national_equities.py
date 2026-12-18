"""Descriptive daily equity returns for national NRC scram candidates.

Event date is a hindsight physical-event label, not a verified public signal.
"""

from __future__ import annotations

import hashlib
import json
from datetime import time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CURATED = ROOT / "data/curated/national-reactors"
PRICE_MANIFEST = ROOT / "data/manifests/national_equity_prices.json"
SUPPORTED = {"dated_parent_security_supported"}
PROVISIONAL = {"endpoint_supported_requires_event_review", "indirect_or_entity_lineage_unresolved"}


def bootstrap(values: np.ndarray) -> tuple[float, float]:
    rng = np.random.default_rng(20261217)
    draws = rng.choice(values, size=(20000, len(values)), replace=True).mean(axis=1)
    return tuple(float(v) for v in np.quantile(draws, [0.025, 0.975]))


def summarize(rows: pd.DataFrame, column: str) -> dict:
    event_means = rows.groupby("event_id")[column].mean().dropna().to_numpy(float)
    if not len(event_means):
        return {"events": 0}
    low, high = bootstrap(event_means)
    return {"events": len(event_means), "issuer_rows": len(rows),
            "event_equal_mean_pct_points": float(event_means.mean()),
            "event_equal_median_pct_points": float(np.median(event_means)),
            "bootstrap_95pct_ci_pct_points": [low, high]}


def main() -> None:
    manifest = json.loads(PRICE_MANIFEST.read_text(encoding="utf-8"))
    price_path = ROOT / manifest["snapshot_path"]
    if hashlib.sha256(price_path.read_bytes()).hexdigest() != manifest["sha256"]:
        raise ValueError("National price snapshot hash mismatch")
    prices = pd.read_csv(price_path, parse_dates=["date"])
    if prices.duplicated(["date", "ticker"]).any():
        raise ValueError("Duplicate national price bar")
    prices = prices.pivot(index="date", columns="ticker", values="adj_close").sort_index()
    sessions = prices["SPY"].dropna().index
    events = pd.read_csv(CURATED / "scram_event_ticker_links.csv", dtype={"docket": str}, keep_default_na=False)
    events = events.loc[events.ticker_status.isin(SUPPORTED | PROVISIONAL) & events.ticker.ne("")].copy()
    review = pd.read_csv(CURATED / "national_scram_notice_review.csv", dtype={"docket": str}, keep_default_na=False)
    if review.event_id.duplicated().any() or len(review) != 260:
        raise ValueError("National notice review must contain 260 unique events")
    events = events.merge(review[["event_id", "review_status", "initial_power_pct_notice",
                                  "nrc_received_utc", "matched_report_url"]],
                          on="event_id", validate="many_to_one")
    case_review = pd.read_csv(CURATED / "national_near_full_case_review.csv", keep_default_na=False)
    if case_review.event_id.duplicated().any() or len(case_review) != 125:
        raise ValueError("Near-full case review must contain 125 unique events")
    events = events.merge(case_review[["event_id", "decision"]].rename(
        columns={"decision": "case_decision"}), on="event_id", how="left", validate="many_to_one")
    events["case_decision"] = events.case_decision.fillna("")
    grouped = events.groupby(["event_id", "ticker"], as_index=False).agg(
        event_date=("event_date", "first"), docket=("docket", "first"),
        reactor=("reactor", "first"), scope=("scope", "first"),
        eligible=("eligible", "first"), owner_share_pct=("ownership_pct", "sum"),
        review_status=("review_status", "first"),
        case_decision=("case_decision", "first"),
        initial_power_pct_notice=("initial_power_pct_notice", "first"),
        nrc_received_utc=("nrc_received_utc", "first"),
        matched_report_url=("matched_report_url", "first"),
        ticker_status=("ticker_status", lambda s: "supported" if s.eq("dated_parent_security_supported").any() else "provisional"),
        owner_names=("eia_owner_name", lambda s: ";".join(sorted(set(s)))),
    )
    output = []
    missing = []
    for row in grouped.itertuples(index=False):
        day = pd.Timestamp(row.event_date)
        pos = int(sessions.searchsorted(day))
        if row.ticker not in prices or pos < 1 or pos + 1 >= len(sessions):
            missing.append({"event_id": row.event_id, "ticker": row.ticker, "reason": "symbol_or_session_unavailable"})
            continue
        before, aligned, after = sessions[pos - 1], sessions[pos], sessions[pos + 1]
        symbols = [row.ticker, "SPY", "XLU"]
        bars = prices.loc[[before, aligned, after], symbols]
        if bars.isna().any().any():
            missing.append({"event_id": row.event_id, "ticker": row.ticker, "reason": "missing_price_bar"})
            continue
        values = {"event_id": row.event_id, "docket": row.docket,
                  "reactor": row.reactor, "event_date": row.event_date,
                  "aligned_session": aligned.date().isoformat(),
                  "next_session": after.date().isoformat(),
                  "ticker": row.ticker, "ticker_status": row.ticker_status,
                  "owner_names": row.owner_names, "owner_share_pct": row.owner_share_pct,
                  "scope": row.scope, "original_pjm_eligible": row.eligible,
                  "review_status": row.review_status,
                  "case_decision": row.case_decision,
                  "initial_power_pct_notice": row.initial_power_pct_notice,
                  "nrc_received_utc": row.nrc_received_utc,
                  "matched_report_url": row.matched_report_url,
                  "price_sha256": manifest["sha256"]}
        for symbol, label in ((row.ticker, "stock"), ("SPY", "spy"), ("XLU", "xlu")):
            values[f"aligned_{label}_pct"] = float((bars.loc[aligned, symbol] / bars.loc[before, symbol] - 1) * 100)
            values[f"next_{label}_pct"] = float((bars.loc[after, symbol] / bars.loc[aligned, symbol] - 1) * 100)
        for window in ("aligned", "next"):
            values[f"{window}_minus_spy_pct"] = values[f"{window}_stock_pct"] - values[f"{window}_spy_pct"]
            values[f"{window}_minus_xlu_pct"] = values[f"{window}_stock_pct"] - values[f"{window}_xlu_pct"]
        # NRC receipt is a verified agency clock, but not verified publication.
        # Use the first complete U.S. session after receipt as a timing sensitivity.
        receipt_local = pd.Timestamp(row.nrc_received_utc).tz_convert("America/New_York")
        full_day = receipt_local.date() + timedelta(days=int(receipt_local.time() >= time(9, 30)))
        full_pos = int(sessions.searchsorted(pd.Timestamp(full_day)))
        if 0 < full_pos < len(sessions):
            full_before, full_session = sessions[full_pos - 1], sessions[full_pos]
            full_bars = prices.loc[[full_before, full_session], symbols]
            if not full_bars.isna().any().any():
                values["receipt_first_full_session"] = full_session.date().isoformat()
                for symbol, label in ((row.ticker, "stock"), ("SPY", "spy"), ("XLU", "xlu")):
                    values[f"receipt_first_full_{label}_pct"] = float(
                        (full_bars.loc[full_session, symbol] / full_bars.loc[full_before, symbol] - 1) * 100)
                for benchmark in ("spy", "xlu"):
                    values[f"receipt_first_full_minus_{benchmark}_pct"] = (
                        values["receipt_first_full_stock_pct"] - values[f"receipt_first_full_{benchmark}_pct"])
        output.append(values)
    returns = pd.DataFrame(output).sort_values(["event_date", "event_id", "ticker"])
    returns.to_csv(CURATED / "national_issuer_daily_returns.csv", index=False)
    pd.DataFrame(missing, columns=["event_id", "ticker", "reason"]).to_csv(
        CURATED / "national_price_missing.csv", index=False)
    summary = {"design": "hindsight event-date descriptive daily returns, not tradable publication-time backtest",
               "price_snapshot_sha256": manifest["sha256"],
               "candidate_event_count": 260,
               "mapped_event_ticker_pairs": len(grouped),
               "priced_event_ticker_pairs": len(returns),
               "missing_event_ticker_pairs": len(missing),
               "priced_distinct_events": int(returns.event_id.nunique()),
               "priced_tickers": sorted(returns.ticker.unique().tolist()),
               "groups": {}}
    for name, group in {
        "supported_only": returns.loc[returns.ticker_status.eq("supported")],
        "supported_outside_pjm": returns.loc[returns.ticker_status.eq("supported") & returns.scope.eq("outside_pjm")],
        "supported_original_pjm": returns.loc[returns.ticker_status.eq("supported") & returns.original_pjm_eligible.eq(True)],
        "confirmed_unplanned_near_full_pjm_all_links": returns.loc[returns.review_status.eq("confirmed_unplanned_near_full_pjm")],
        "near_full_unreviewed_all_links": returns.loc[returns.review_status.eq("near_full_scram_requires_review")],
        "fault_trip_text_supported_candidate_all_links": returns.loc[
            returns.case_decision.eq("fault_trip_text_supported_candidate")],
        "including_provisional": returns,
    }.items():
        summary["groups"][name] = {
            metric: summarize(group, metric)
            for metric in ("aligned_minus_spy_pct", "next_minus_spy_pct",
                           "aligned_minus_xlu_pct", "next_minus_xlu_pct",
                           "receipt_first_full_minus_spy_pct", "receipt_first_full_minus_xlu_pct")
        }
    (CURATED / "national_equity_daily_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "groups"}, indent=2))


if __name__ == "__main__":
    main()
