"""Measure the incremental forecast value of perfect unplanned-trip onset knowledge.

Fit on 2018–2022 and evaluate on 2023. The oracle knows the exact onset of
reviewed unplanned trips at the day-before forecast cutoff. It does not know
the magnitude or duration of each derating.
"""

from __future__ import annotations

from datetime import date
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
STORM_ID = "2022:37"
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


def oracle_labels(panel: pd.DataFrame, candidates: list[dict]) -> pd.DataFrame:
    panel = panel.copy()
    panel["oracle_fraction"] = 0.0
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
        partial_fraction = ((start_hour + pd.Timedelta(hours=1)) - onset).total_seconds() / 3600
        if start_hour in panel.index:
            panel.at[start_hour, "oracle_fraction"] = max(panel.at[start_hour, "oracle_fraction"], partial_fraction)
            panel.at[start_hour, "oracle_event_id"] = event["event_id"]
        full_start = onset.ceil("h")
        # Six complete post-onset hours, as in the existing trip-response study.
        for hour in pd.date_range(full_start, periods=6, freq="h"):
            if hour in panel.index:
                panel.at[hour, "oracle_fraction"] = 1.0
                panel.at[hour, "oracle_event_id"] = event["event_id"]
                panel.at[hour, "oracle_post_full_hour"] = True
    return panel


def analysis_rows(panel: pd.DataFrame) -> pd.DataFrame:
    required = ["rt_lmp", "da_archive_lmp", "archive_spread"]
    okay = panel[required].notna().all(axis=1) & ~panel.rt_conflict & ~panel.da_conflict
    return panel.loc[okay].copy()


def design(frame: pd.DataFrame, *, include_da: bool, oracle: bool) -> np.ndarray:
    columns = [np.ones(len(frame))]
    if include_da:
        columns.append(frame.da_archive_lmp.to_numpy(dtype=float))
    for column, levels in (("local_hour", range(1, 24)), ("day_of_week", range(1, 7)),
                           ("month", range(2, 13))):
        columns.extend(frame[column].eq(value).to_numpy(dtype=float) for value in levels)
    if oracle:
        columns.append(frame.oracle_fraction.to_numpy(dtype=float))
    return np.column_stack(columns)


def event_ci(scored: pd.DataFrame) -> list[float] | None:
    event_means = scored.loc[scored.oracle_fraction.gt(0)].groupby("oracle_event_id").improvement.mean().to_numpy()
    if len(event_means) < 2:
        return None
    rng = np.random.default_rng(SEED)
    draws = rng.choice(event_means, size=(BOOTSTRAP_DRAWS, len(event_means)), replace=True).mean(axis=1)
    return np.quantile(draws, [0.025, 0.975]).tolist()


def fit_and_score(train: pd.DataFrame, evaluation: pd.DataFrame, *, include_da: bool,
                  target: str) -> tuple[dict, pd.DataFrame]:
    baseline_train = design(train, include_da=include_da, oracle=False)
    oracle_train = design(train, include_da=include_da, oracle=True)
    baseline_eval = design(evaluation, include_da=include_da, oracle=False)
    oracle_eval = design(evaluation, include_da=include_da, oracle=True)
    baseline_coef = np.linalg.lstsq(baseline_train, train[target].to_numpy(dtype=float), rcond=None)[0]
    oracle_coef = np.linalg.lstsq(oracle_train, train[target].to_numpy(dtype=float), rcond=None)[0]
    actual = evaluation[target].to_numpy(dtype=float)
    baseline_pred = baseline_eval @ baseline_coef
    oracle_pred = oracle_eval @ oracle_coef
    scored = evaluation[["delivery_date", "oracle_event_id", "oracle_fraction", "oracle_post_full_hour"]].copy()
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
    for period in PERIODS:
        panel, manifest_hashes[period] = source_panel(period, config)
        panels[period] = analysis_rows(oracle_labels(panel, reviewed[period]["candidates"]))
        print(f"Prepared {period}: {len(panels[period])} complete price hours", flush=True)
    train = panels["development"]
    evaluation = panels["validation"]
    rows = []
    event_predictions = []
    for include_da in (False, True):
        for exclude_storm in (False, True):
            fitted = train[train.oracle_event_id.ne(STORM_ID)] if exclude_storm else train
            for target in ("rt_lmp", "archive_spread"):
                result, scored = fit_and_score(fitted, evaluation, include_da=include_da, target=target)
                label = "calendar+archived_DA" if include_da else "calendar_only"
                key = f"{label}|{'exclude_Elliott' if exclude_storm else 'all_train'}|{target}"
                rows.append({"model": key, "include_archived_da": include_da,
                             "exclude_elliott_from_training": exclude_storm, "target": target, **result})
                events = scored[scored.oracle_fraction.gt(0)].copy()
                events["model"] = key
                events["hour_start_utc"] = events.index
                event_predictions.append(events.reset_index(drop=True))
    pd.concat(event_predictions, ignore_index=True).to_csv(OUTPUT / "event_hour_predictions.csv", index=False)
    payload = {"design": {"forecast_cutoff": "16:00 America/New_York on the day before each delivery date",
                           "oracle_feature": "fraction of onset hour plus six complete post-trip hours",
                           "training_period": "2018-2022", "evaluation_period": "2023",
                           "archived_DA_publication_verified": False,
                           "outage_size_and_duration_known": False},
               "provenance": {"raw_input_manifest_sha256": manifest_hashes,
                              "reviewed_trips_sha256": hashlib.sha256(reviewed_path.read_bytes()).hexdigest()},
               "models": rows}
    (OUTPUT / "results.json").write_text(json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8")
    lines = ["# Perfect trip-onset information forecast test", "",
             "Fit on 2018–2022; evaluate on 2023. At a hypothetical 16:00 Eastern cutoff the day before delivery, compare the same linear calendar model with and without exact future onset times for reviewed, unplanned reactor trips. The oracle feature covers the remaining fraction of the onset hour and six subsequent full hours. Targets are PJM RTO real-time LMP and RT minus DA spread, in USD/MWh. The archived DA price is a separate sensitivity because its historical posting time/version is unverified.", "",
             "| Inputs | Training | Target | 2023 events | All-hour MAE change | Trip-hour MAE change | Trip-hour 95% CI | Oracle coefficient |",
             "| --- | --- | --- | ---: | ---: | ---: | --- | ---: |"]
    for row in rows:
        ci = row["event_improvement_ci95"]
        ci_text = f"[{ci[0]:+.2f}, {ci[1]:+.2f}]" if ci else "n/a"
        lines.append(f"| {'calendar + archived DA' if row['include_archived_da'] else 'calendar only'} | "
                     f"{'without Elliott' if row['exclude_elliott_from_training'] else 'all years'} | "
                     f"{'RT LMP' if row['target'] == 'rt_lmp' else 'RT−DA spread'} | "
                     f"{row['evaluation_events']} | {row['all_hours']['mae_improvement']:+.3f} | "
                     f"{row['event_and_post_hours']['mae_improvement']:+.3f} | {ci_text} | "
                     f"{row['oracle_coefficient_usd_per_mwh']:+.2f} |")
    lines += ["", "Positive MAE change means the oracle forecast was more accurate. The CI resamples events, not individual hours. Each trip gets equal weight in that interval. The coefficient is an association learned from training data; it is not a causal price impact.", "",
              "## Limits", "",
              "The reviewed ledger contains exact trip onset, not hourly lost MW or recovery time. This is a perfect **trip-onset** test, not a perfect derating-MW test. The primary calendar-only input set avoids relying on unverified historical publication times. The archived-DA sensitivity uses a retrospective price vintage; the 2023 DA posting audit has not established its point-in-time availability at the stated cutoff. Historical NRC notification time also differs from public posting time. The 2023 events have already been studied elsewhere in the project, so this is an evaluation slice rather than a pristine holdout. No weather forecast archive is included; the result cannot attribute price changes causally to the trip.", "",
              "Reproduce with `python -m research.perfect_info_trip_forecast` from the project root. Event-hour forecasts are in `event_hour_predictions.csv` and exact results/input hashes in `results.json`.", ""]
    (OUTPUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUTPUT / 'report.md'}")


if __name__ == "__main__":
    main()
