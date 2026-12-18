"""Descriptive daily equity returns around NRC receipt of unplanned reactor trips.

NRC notification time is agency receipt, not verified public posting. These
outputs cannot be interpreted as a tradable or causal notice response.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
CURATED = ROOT / "data/curated/equity-event-study"
MAPPING = ROOT / "data/curated/equity-mapping/event_coverage.csv"
NOTICES = CURATED / "notices.csv"
PRICE_MANIFEST = ROOT / "data/raw/equity-prices/manifest.json"
EXPLICIT_FLAGS = {
    "weather_causal;coincident_other_unit_reduction",
    "system_wide_winter_storm",
    "planned_testing_trigger",
    "planned_coastdown_baseline",
    "operational_switching_trigger",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def phase_and_sessions(ts: pd.Timestamp, sessions: pd.DatetimeIndex) -> tuple[str, int, int]:
    local = ts.tz_convert("America/New_York")
    day = pd.Timestamp(local.date())
    pos = int(sessions.searchsorted(day))
    trading_day = pos < len(sessions) and sessions[pos] == day
    minute = local.hour * 60 + local.minute + local.second / 60
    if not trading_day:
        phase = "nontrading_day"
        aligned = full = pos
    elif minute <= 9 * 60 + 30:
        phase = "preopen"
        aligned = full = pos
    elif minute < 16 * 60:
        phase = "during_session"
        aligned, full = pos, pos + 1
    else:
        phase = "after_close"
        aligned = full = pos + 1
    if aligned >= len(sessions) or full >= len(sessions):
        raise ValueError(f"No following price session for {ts}")
    return phase, aligned, full


def mean_ci(values: np.ndarray, seed: int = 917, samples: int = 20000) -> list[float]:
    rng = np.random.default_rng(seed)
    draws = rng.choice(values, size=(samples, len(values)), replace=True).mean(axis=1)
    return [float(x) for x in np.quantile(draws, [0.025, 0.975])]


def summarize(frame: pd.DataFrame, metric: str) -> dict:
    # Average co-owner securities within an outage before resampling outages.
    event_means = frame.groupby("event_id", sort=True)[metric].mean().to_numpy(dtype=float)
    return {
        "issuer_observations": int(len(frame)),
        "distinct_outages": int(len(event_means)),
        "event_equal_mean_pct": float(event_means.mean()),
        "event_median_pct": float(np.median(event_means)),
        "outages_with_negative_mean_pct": float((event_means < 0).mean() * 100),
        "bootstrap_95pct_ci_for_mean_pct": mean_ci(event_means),
    }


def matched_day_placebo(
    frame: pd.DataFrame, notices: pd.DataFrame, prices: pd.DataFrame,
    sessions: pd.DatetimeIndex, metric: str, draws: int = 20000,
    match_weekday: bool = False,
) -> dict:
    """Same quarter and issuer basket, optionally weekday; no nearby trip."""
    close = prices.pivot(index="date", columns="historical_symbol", values="adj_close").reindex(sessions)
    daily = close.pct_change(fill_method=None) * 100
    benchmark = "SPY" if metric.endswith("spy_pct") else "XLU"
    banned = set()
    for notice in notices.itertuples(index=False):
        _, _, full = phase_and_sessions(pd.Timestamp(notice.notification_utc), sessions)
        banned.update(range(max(1, full - 5), min(len(sessions), full + 6)))
    rng = np.random.default_rng(20261213)
    per_event = []
    candidate_counts = []
    for _, group in frame.groupby("event_id", sort=True):
        event_day = pd.Timestamp(group.first_full_session.iloc[0])
        tickers = sorted(group.ticker.unique())
        eligible = [
            i for i, day in enumerate(sessions)
            if i > 0 and i not in banned and day.year == event_day.year
            and day.quarter == event_day.quarter
            and (not match_weekday or day.weekday() == event_day.weekday())
            and pd.notna(daily.loc[day, tickers + [benchmark]]).all()
        ]
        if len(eligible) < (3 if match_weekday else 10):
            raise ValueError(f"Too few placebo sessions for {group.event_id.iloc[0]}")
        candidate_counts.append(len(eligible))
        per_event.append(np.array([
            float((daily.iloc[i][tickers] - daily.iloc[i][benchmark]).mean())
            for i in eligible
        ]))
    observed = float(frame.groupby("event_id", sort=True)[metric].mean().mean())
    null = np.zeros(draws)
    for candidates in per_event:
        null += rng.choice(candidates, size=draws) / len(per_event)
    null_mean = float(null.mean())
    two_sided = float((1 + np.count_nonzero(np.abs(null - null_mean) >= abs(observed - null_mean))) / (draws + 1))
    return {
        "outages": len(per_event),
        "candidate_sessions_min": min(candidate_counts),
        "candidate_sessions_median": float(np.median(candidate_counts)),
        "observed_event_equal_mean_pct": observed,
        "matched_day_null_mean_pct": null_mean,
        "matched_day_null_95pct_interval_pct": [float(x) for x in np.quantile(null, [0.025, 0.975])],
        "two_sided_randomization_p": two_sided,
        "draws": draws,
        "weekday_matched": match_weekday,
    }


def main() -> None:
    manifest = json.loads(PRICE_MANIFEST.read_text(encoding="utf-8"))
    price_file = ROOT / manifest["snapshot_path"]
    if sha256(price_file) != manifest["sha256"]:
        raise ValueError("Price snapshot hash mismatch")
    prices = pd.read_csv(price_file, parse_dates=["date"])
    if prices.duplicated(["date", "historical_symbol"]).any():
        raise ValueError("Duplicate price bar")
    if prices.adj_close.isna().any() or (prices.adj_close <= 0).any():
        raise ValueError("Invalid adjusted close")
    bars = prices.set_index(["date", "historical_symbol"]).sort_index()
    sessions = pd.DatetimeIndex(prices.loc[prices.historical_symbol.eq("SPY"), "date"].sort_values())
    if sessions.has_duplicates:
        raise ValueError("Duplicate benchmark session")
    mapping = pd.read_csv(MAPPING, dtype={"event_id": str, "reactor_id": str}).fillna("")
    notices = pd.read_csv(NOTICES, dtype={"event_id": str, "reactor_id": str}).fillna("")
    if mapping.event_id.duplicated().any() or notices.event_id.duplicated().any():
        raise ValueError("Duplicate event")
    if set(mapping.event_id) != set(notices.event_id):
        raise ValueError("Event universe mismatch")
    events = notices.merge(mapping, on="event_id", validate="one_to_one", suffixes=("", "_mapping"))
    if not events.reactor_id.eq(events.reactor_id_mapping).all():
        raise ValueError("Mapping and notice reactor identifiers disagree")
    rows = []
    for event in events.itertuples(index=False):
        if event.status != "public_mapped":
            continue
        receipt = pd.Timestamp(event.notification_utc)
        onset = pd.Timestamp(event.onset_utc)
        phase, aligned, full = phase_and_sessions(receipt, sessions)
        _, onset_aligned, _ = phase_and_sessions(onset, sessions)
        if min(aligned, full) < 2 or max(aligned, full) + 1 >= len(sessions):
            raise ValueError(f"Insufficient price window for {event.event_id}")
        for ticker in event.public_tickers.split(";"):
            if not ticker:
                raise ValueError(f"Missing ticker for {event.event_id}")
            # Prior close -> receipt-aligned close; next close; first full session.
            windows = {
                "prior_1d": (aligned - 2, aligned - 1),
                "aligned_1d": (aligned - 1, aligned),
                "next_1d": (aligned, aligned + 1),
                "full_1d": (full - 1, full),
            }
            row = {
                "event_id": event.event_id,
                "reactor_id": event.reactor_id,
                "reactor": event.reactor,
                "ticker": ticker,
                "onset_utc": event.onset_utc,
                "nrc_receipt_utc": event.notification_utc,
                "nrc_receipt_et": event.notification_et,
                "receipt_phase": phase,
                "onset_aligned_session": sessions[onset_aligned].date().isoformat(),
                "receipt_aligned_session": sessions[aligned].date().isoformat(),
                "first_full_session": sessions[full].date().isoformat(),
                "onset_receipt_same_session": bool(onset_aligned == aligned),
                "prior_window_contains_onset": bool(onset_aligned == aligned - 1),
                "public_posting_verified": bool(event.publication_verified),
                "confounder_flag": event.confounder_flag,
                "explicit_confounder_flag": bool(event.confounder_flag in EXPLICIT_FLAGS),
                "nrc_notice_url": event.audited_source_url,
                "nrc_report_date": event.nrc_report_date,
                "price_snapshot_sha256": manifest["sha256"],
            }
            for window, (first, last) in windows.items():
                start, end = sessions[first], sessions[last]
                if ticker == "EXC" and start < pd.Timestamp("2022-02-02") <= end:
                    raise ValueError("EXC return crosses CEG separation")
                row[f"{window}_start"] = start.date().isoformat()
                row[f"{window}_end"] = end.date().isoformat()
                for symbol, label in ((ticker, "stock"), ("SPY", "spy"), ("XLU", "xlu")):
                    try:
                        old = float(bars.loc[(start, symbol), "adj_close"])
                        new = float(bars.loc[(end, symbol), "adj_close"])
                    except KeyError as exc:
                        raise ValueError(f"Missing {symbol} price for {event.event_id}, {window}") from exc
                    row[f"{window}_{label}_pct"] = (new / old - 1) * 100
                row[f"{window}_abnormal_spy_pct"] = row[f"{window}_stock_pct"] - row[f"{window}_spy_pct"]
                row[f"{window}_abnormal_xlu_pct"] = row[f"{window}_stock_pct"] - row[f"{window}_xlu_pct"]
            row["aligned_session_volume"] = int(bars.loc[(sessions[aligned], ticker), "volume"])
            row["first_full_session_volume"] = int(bars.loc[(sessions[full], ticker), "volume"])
            row["zero_volume_window"] = bool(row["aligned_session_volume"] == 0 or row["first_full_session_volume"] == 0)
            rows.append(row)
    result = pd.DataFrame(rows).sort_values(["nrc_receipt_utc", "event_id", "ticker"])
    if result.duplicated(["event_id", "ticker"]).any():
        raise ValueError("Duplicate issuer-event")
    CURATED.mkdir(parents=True, exist_ok=True)
    result.to_csv(CURATED / "issuer_event_returns.csv", index=False)
    groups = {
        "all_mapped": result,
        "excluding_berkshire": result.loc[result.ticker.ne("BRK.B")],
        "excluding_berkshire_and_identified_confounders": result.loc[
            result.ticker.ne("BRK.B") & ~result.explicit_confounder_flag
        ],
    }
    summary = {
        "design": "Descriptive close-to-close equity returns aligned to NRC agency receipt; public posting unknown",
        "price_source_manifest": str(PRICE_MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        "price_snapshot_sha256": manifest["sha256"],
        "mapping_sha256": sha256(MAPPING),
        "notices_sha256": sha256(NOTICES),
        "eligible_outages": int(len(events)),
        "mapped_outages": int(result.event_id.nunique()),
        "unmapped_outages": int(len(events) - result.event_id.nunique()),
        "issuer_event_observations": int(len(result)),
        "distinct_tickers": sorted(result.ticker.unique().tolist()),
        "verified_public_postings": int(result.loc[result.public_posting_verified, "event_id"].nunique()),
        "same_onset_receipt_session_outages": int(result.loc[result.onset_receipt_same_session, "event_id"].nunique()),
        "prior_window_contains_onset_outages": int(result.loc[result.prior_window_contains_onset, "event_id"].nunique()),
        "receipt_phase_outages": result.drop_duplicates("event_id").receipt_phase.value_counts().to_dict(),
        "explicitly_flagged_outages": int(result.loc[result.explicit_confounder_flag, "event_id"].nunique()),
        "zero_volume_issuer_observations": int(result.zero_volume_window.sum()),
        "same_ticker_receipt_session_duplicates": int(result.duplicated(["ticker", "receipt_aligned_session"]).sum()),
        "groups": {
            name: {
                metric: summarize(group, metric)
                for metric in (
                    "prior_1d_abnormal_spy_pct", "aligned_1d_abnormal_spy_pct",
                    "next_1d_abnormal_spy_pct", "full_1d_abnormal_spy_pct",
                    "full_1d_abnormal_xlu_pct",
                )
            }
            for name, group in groups.items()
        },
        "by_ticker_full_1d_spy": {
            ticker: summarize(group, "full_1d_abnormal_spy_pct")
            for ticker, group in result.groupby("ticker", sort=True)
        },
        "matched_day_placebo_excluding_berkshire": {
            metric: matched_day_placebo(
                groups["excluding_berkshire"], notices, prices, sessions, metric
            )
            for metric in ("full_1d_abnormal_spy_pct", "full_1d_abnormal_xlu_pct")
        },
        "matched_day_weekday_placebo_excluding_berkshire": {
            metric: matched_day_placebo(
                groups["excluding_berkshire"], notices, prices, sessions, metric,
                match_weekday=True,
            )
            for metric in ("full_1d_abnormal_spy_pct", "full_1d_abnormal_xlu_pct")
        },
        "matched_day_weekday_placebo_excluding_berkshire_and_identified_confounders": {
            metric: matched_day_placebo(
                groups["excluding_berkshire_and_identified_confounders"],
                notices, prices, sessions, metric, match_weekday=True,
            )
            for metric in ("full_1d_abnormal_spy_pct", "full_1d_abnormal_xlu_pct")
        },
    }
    (CURATED / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("groups", "by_ticker_full_1d_spy")}, indent=2))
    for name, metrics in summary["groups"].items():
        print(name, {k: (round(v["event_equal_mean_pct"], 3), v["distinct_outages"]) for k, v in metrics.items()})


if __name__ == "__main__":
    main()
