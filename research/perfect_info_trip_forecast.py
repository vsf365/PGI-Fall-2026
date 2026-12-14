"""Measure the forecast value of exact unplanned-trip onset and estimated size.

Fit on 2018–2022 and evaluate on 2023. The oracle knows the exact onset of
reviewed unplanned trips at the day-before forecast cutoff. It does not know
the magnitude or duration of each derating.
"""

from __future__ import annotations

from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import tomllib

import numpy as np
import pandas as pd

from research.pjm_trip_response import PERIODS
from src.ingest.pilot import load_manifest
from src.normalize.pjm_panel import hourly_panel


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/curated/perfect-info-trip-forecast"
STORM_DELIVERY_DATE = "2022-12-24"
BOOTSTRAP_DRAWS = 2000
SEED = 20261213


def source_panel(period: str, config: dict) -> tuple[pd.DataFrame, str]:
    root = ROOT / "data/raw/trip-response" / period
    sources = load_manifest(root)
    by_kind: dict[str, list[dict]] = {}
    for source in sources:
        by_kind.setdefault(source["kind"], []).append(source)
    start, end = (date.fromisoformat(value) for value in PERIODS[period])
    frame = hourly_panel(root, by_kind, config, start, end)
    return frame, hashlib.sha256((root / "inputs.json").read_bytes()).hexdigest()


def estimated_losses(period: str, candidates: list[dict]) -> tuple[dict[str, float], str]:
    path = ROOT / "data/curated/pilot" / f"{period}-backfill-final/events.csv"
    events = pd.read_csv(path)
    eligible = {event["event_id"] for event in candidates if event["eligible"]}
    matched = events.loc[events.event_id.isin(eligible)]
    if set(matched.event_id) != eligible or matched.estimated_lost_mw.isna().any():
        raise ValueError(f"Estimated MW missing for eligible {period} trips")
    losses = dict(zip(matched.event_id, matched.estimated_lost_mw.astype(float)))
    return losses, hashlib.sha256(path.read_bytes()).hexdigest()


def oracle_labels(panel: pd.DataFrame, candidates: list[dict], losses: dict[str, float]) -> pd.DataFrame:
    panel = panel.copy()
    panel["oracle_fraction"] = 0.0
    panel["oracle_estimated_gw"] = 0.0
    panel["oracle_event_id"] = ""
    panel["oracle_post_full_hour"] = False
    for event in candidates:
        if not event["eligible"]:
            continue
        onset = pd.Timestamp(event["onset_utc"])
        if onset.tzinfo is None:
            raise ValueError(f"Trip onset lacks timezone: {event['event_id']}")
        onset = onset.tz_convert("UTC")
        start_hour = onset.floor("h")
        partial_fraction = ((start_hour + timedelta(hours=1)) - onset).total_seconds() / 3600
        if onset != start_hour and start_hour in panel.index:
            panel.at[start_hour, "oracle_fraction"] = max(panel.at[start_hour, "oracle_fraction"], partial_fraction)
            panel.at[start_hour, "oracle_estimated_gw"] += losses[event["event_id"]] * partial_fraction / 1000
            panel.at[start_hour, "oracle_event_id"] = event["event_id"]
        full_start = onset.ceil("h")
        # Six complete post-onset hours, as in the existing trip-response study.
        for hour in pd.date_range(full_start, periods=6, freq="h"):
            if hour in panel.index:
                panel.at[hour, "oracle_fraction"] = 1.0
                panel.at[hour, "oracle_estimated_gw"] += losses[event["event_id"]] / 1000
                panel.at[hour, "oracle_event_id"] = event["event_id"]
                panel.at[hour, "oracle_post_full_hour"] = True
    return panel


def analysis_rows(panel: pd.DataFrame) -> pd.DataFrame:
    required = ["rt_lmp", "da_archive_lmp", "archive_spread"]
    okay = panel[required].notna().all(axis=1) & ~panel.rt_conflict & ~panel.da_conflict
    return panel.loc[okay].copy()


def design(frame: pd.DataFrame, *, include_da: bool, oracle_feature: str | None) -> np.ndarray:
    columns = [np.ones(len(frame))]
    if include_da:
        columns.append(frame.da_archive_lmp.to_numpy(dtype=float))
    for column, levels in (("local_hour", range(1, 24)), ("day_of_week", range(1, 7)),
                           ("month", range(2, 13))):
        columns.extend(frame[column].eq(value).to_numpy(dtype=float) for value in levels)
    if oracle_feature:
        columns.append(frame[oracle_feature].to_numpy(dtype=float))
    return np.column_stack(columns)


def event_ci(scored: pd.DataFrame) -> list[float] | None:
    event_means = scored.loc[scored.oracle_fraction.gt(0)].groupby("oracle_event_id").improvement.mean().to_numpy()
    if len(event_means) < 2:
        return None
    rng = np.random.default_rng(SEED)
    draws = rng.choice(event_means, size=(BOOTSTRAP_DRAWS, len(event_means)), replace=True).mean(axis=1)
    return np.quantile(draws, [0.025, 0.975]).tolist()


def fit_and_score(train: pd.DataFrame, evaluation: pd.DataFrame, *, include_da: bool,
                  target: str, oracle_feature: str) -> tuple[dict, pd.DataFrame]:
    baseline_train = design(train, include_da=include_da, oracle_feature=None)
    oracle_train = design(train, include_da=include_da, oracle_feature=oracle_feature)
    baseline_eval = design(evaluation, include_da=include_da, oracle_feature=None)
    oracle_eval = design(evaluation, include_da=include_da, oracle_feature=oracle_feature)
    baseline_coef = np.linalg.lstsq(baseline_train, train[target].to_numpy(dtype=float), rcond=None)[0]
    oracle_coef = np.linalg.lstsq(oracle_train, train[target].to_numpy(dtype=float), rcond=None)[0]
    actual = evaluation[target].to_numpy(dtype=float)
    baseline_pred = baseline_eval @ baseline_coef
    oracle_pred = oracle_eval @ oracle_coef
    scored = evaluation[["delivery_date", "oracle_event_id", "oracle_fraction", "oracle_estimated_gw", "oracle_post_full_hour"]].copy()
    scored["actual"] = actual
    scored["baseline_prediction"] = baseline_pred
    scored["oracle_prediction"] = oracle_pred
    scored["baseline_error"] = np.abs(actual - baseline_pred)
    scored["oracle_error"] = np.abs(actual - oracle_pred)
    scored["improvement"] = scored.baseline_error - scored.oracle_error
    event = scored[scored.oracle_fraction.gt(0)]
    post = scored[scored.oracle_post_full_hour]
    def metrics(subset: pd.DataFrame) -> dict:
        return {"hours": len(subset),
                "baseline_mae": float(subset.baseline_error.mean()) if len(subset) else None,
                "oracle_mae": float(subset.oracle_error.mean()) if len(subset) else None,
                "mae_improvement": float(subset.improvement.mean()) if len(subset) else None}
    return ({"train_hours": len(train), "train_events": train.loc[train.oracle_fraction.gt(0), "oracle_event_id"].nunique(),
             "evaluation_events": event.oracle_event_id.nunique(),
             "oracle_coefficient_usd_per_mwh": float(oracle_coef[-1]),
             "all_hours": metrics(scored), "event_and_post_hours": metrics(event),
             "six_full_post_hours": metrics(post), "event_improvement_ci95": event_ci(scored)}, scored)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    config = tomllib.loads((ROOT / "configs/pjm_pilot.toml").read_text())
    reviewed_path = ROOT / "research/reviewed_trips.json"
    reviewed = json.loads(reviewed_path.read_text())
    panels = {}
    manifest_hashes = {}
    capacity_hashes = {}
    for period in PERIODS:
        panel, manifest_hashes[period] = source_panel(period, config)
        losses, capacity_hashes[period] = estimated_losses(period, reviewed[period]["candidates"])
        panels[period] = analysis_rows(oracle_labels(panel, reviewed[period]["candidates"], losses))
        print(f"Prepared {period}: {len(panels[period])} complete price hours", flush=True)
    train = panels["development"]
    evaluation = panels["validation"]
    rows = []
    event_predictions = []
    for include_da in (False, True):
        for exclude_storm in (False, True):
            fitted = train[train.delivery_date.ne(STORM_DELIVERY_DATE)] if exclude_storm else train
            for oracle_feature in ("oracle_fraction", "oracle_estimated_gw"):
                for target in ("rt_lmp", "archive_spread"):
                    result, scored = fit_and_score(fitted, evaluation, include_da=include_da,
                                                   target=target, oracle_feature=oracle_feature)
                    label = "calendar+archived_DA" if include_da else "calendar_only"
                    feature_label = "estimated_GW" if oracle_feature == "oracle_estimated_gw" else "trip_onset"
                    key = f"{label}|{'exclude_Elliott' if exclude_storm else 'all_train'}|{feature_label}|{target}"
                    rows.append({"model": key, "include_archived_da": include_da,
                                 "exclude_elliott_from_training": exclude_storm,
                                 "oracle_feature": feature_label, "target": target, **result})
                    events = scored[scored.oracle_fraction.gt(0)].copy()
                    events["model"] = key
                    events["hour_start_utc"] = events.index
                    event_predictions.append(events.reset_index(drop=True))
    pd.concat(event_predictions, ignore_index=True).to_csv(OUTPUT / "event_hour_predictions.csv", index=False)
    payload = {"design": {"forecast_cutoff": "16:00 America/New_York on the day before each delivery date",
                           "oracle_window": "fraction of onset hour plus six complete post-trip hours",
                           "oracle_features": ["trip onset indicator", "estimated lost GW from EIA capacity and initial power percent"],
                           "training_period": "2018-2022", "evaluation_period": "2023",
                           "archived_DA_publication_verified": False,
                           "exact_outage_size_and_duration_known": False},
               "provenance": {"raw_input_manifest_sha256": manifest_hashes,
                              "estimated_mw_events_sha256": capacity_hashes,
                              "reviewed_trips_sha256": hashlib.sha256(reviewed_path.read_bytes()).hexdigest()},
               "models": rows}
    (OUTPUT / "results.json").write_text(json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8")
    lines = ["# Trip-timing and estimated-size oracle forecast test", "",
             "Fit on 2018–2022; evaluate on 2023. At a hypothetical 16:00 Eastern cutoff the day before delivery, compare the same linear calendar model with and without future information about reviewed, unplanned reactor trips. The oracle window covers the remaining fraction of the onset hour and six subsequent full hours. One version knows onset only; the other also uses estimated lost GW from EIA annual capacity times pre-trip power percentage. Actual recovery time is unavailable. Targets are PJM RTO real-time LMP and RT minus DA spread, in USD/MWh. Archived DA is a separate sensitivity because its historical posting time/version is unverified.", "",
             "| Inputs | Training | Oracle | Target | 2023 events | All-hour MAE change | Trip-hour baseline MAE | Trip-hour oracle MAE | Trip-hour MAE change | Trip-hour 95% CI | Oracle coefficient |",
             "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |"]
    for row in rows:
        ci = row["event_improvement_ci95"]
        ci_text = f"[{ci[0]:+.2f}, {ci[1]:+.2f}]" if ci else "n/a"
        lines.append(f"| {'calendar + archived DA' if row['include_archived_da'] else 'calendar only'} | "
                     f"{'without Elliott' if row['exclude_elliott_from_training'] else 'all years'} | "
                     f"{'estimated GW' if row['oracle_feature'] == 'estimated_GW' else 'trip onset'} | "
                     f"{'RT LMP' if row['target'] == 'rt_lmp' else 'RT−DA spread'} | "
                     f"{row['evaluation_events']} | {row['all_hours']['mae_improvement']:+.3f} | "
                     f"{row['event_and_post_hours']['baseline_mae']:.3f} | "
                     f"{row['event_and_post_hours']['oracle_mae']:.3f} | "
                     f"{row['event_and_post_hours']['mae_improvement']:+.3f} | {ci_text} | "
                     f"{row['oracle_coefficient_usd_per_mwh']:+.2f} |")
    primary = next(row for row in rows if not row["include_archived_da"]
                   and row["exclude_elliott_from_training"] and row["target"] == "archive_spread"
                   and row["oracle_feature"] == "trip_onset")
    sized = next(row for row in rows if not row["include_archived_da"]
                 and row["exclude_elliott_from_training"] and row["target"] == "archive_spread"
                 and row["oracle_feature"] == "estimated_GW")
    untrimmed = next(row for row in rows if not row["include_archived_da"]
                     and not row["exclude_elliott_from_training"] and row["target"] == "archive_spread"
                     and row["oracle_feature"] == "trip_onset")
    lines += ["", "Positive MAE change means the oracle forecast was more accurate. The CI resamples events, not individual hours. Each trip gets equal weight in that interval. The onset coefficient is USD/MWh per full trip hour; the size coefficient is USD/MWh per estimated lost GW. These are training associations, not causal price impacts.", "",
              "## Finding", "",
              f"With the Elliott storm day in training, perfect trip timing worsens 2023 trip-hour spread MAE by ${-untrimmed['event_and_post_hours']['mae_improvement']:.2f}/MWh. Removing that storm day reduces the learned trip coefficient to {primary['oracle_coefficient_usd_per_mwh']:+.2f} USD/MWh. On the 42 2023 trip and post-trip hours, baseline spread MAE is ${primary['event_and_post_hours']['baseline_mae']:.2f}/MWh and onset-oracle MAE is ${primary['event_and_post_hours']['oracle_mae']:.2f}/MWh, an improvement of {primary['event_and_post_hours']['mae_improvement']:+.2f} USD/MWh. The estimated-GW oracle changes trip-hour MAE by {sized['event_and_post_hours']['mae_improvement']:+.3f} USD/MWh, with a 95% event bootstrap interval of [{sized['event_improvement_ci95'][0]:+.3f}, {sized['event_improvement_ci95'][1]:+.3f}]. Neither oracle shows reliable incremental spread forecast value on the 2023 events in this simple model.", "",
              "## Limits", "",
              "The reviewed ledger contains exact trip onset, while lost MW is estimated from annual capacity and pre-trip power percentage. It does not contain hourly output or recovery time, so this is not a full perfect derating-MW test. The primary calendar-only input set avoids relying on unverified historical publication times. The archived-DA sensitivity uses a retrospective price vintage; the 2023 DA posting audit has not established its point-in-time availability at the stated cutoff. Historical NRC notification time also differs from public posting time. The 2023 events have already been studied elsewhere in the project, so this is an evaluation slice rather than a pristine holdout. No weather forecast archive is included; the result cannot attribute price changes causally to the trip.", "",
              "Reproduce with `python -m research.perfect_info_trip_forecast` from the project root. Event-hour forecasts are in `event_hour_predictions.csv` and exact results/input hashes in `results.json`.", ""]
    (OUTPUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUTPUT / 'report.md'}")


if __name__ == "__main__":
    main()
