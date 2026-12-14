"""Compare hourly PJM price paths around physical trip and NRC notice times."""

from __future__ import annotations

from datetime import date, timedelta
import json
from pathlib import Path
import tomllib

import pandas as pd

from research.rebuild_trip_study import PERIODS, notification_times
from src.ingest.pilot import load_manifest
from src.normalize.pjm_panel import hourly_panel


ROOT = Path(__file__).resolve().parents[1]
TZ = "America/New_York"
OFFSETS = range(-3, 9)
CONTROL_WEEKS = (-4, -3, -2, -1, 1, 2, 3, 4)


def shift_local_week(timestamp: pd.Timestamp, weeks: int) -> pd.Timestamp | None:
    shifted = timestamp + pd.Timedelta(days=7 * weeks)
    original_local = timestamp.tz_convert(TZ)
    shifted_local = shifted.tz_convert(TZ)
    if (shifted_local.hour != original_local.hour
            or shifted_local.weekday() != original_local.weekday()):
        return None
    return shifted


def event_days(candidates: list[dict]) -> set[date]:
    result = set()
    for row in candidates:
        day = date.fromisoformat(row["event_date"])
        result.update(day + timedelta(days=offset) for offset in (-1, 0, 1))
    return result


def hourly_anomaly(panel: pd.DataFrame, target: pd.Timestamp, blocked: set[date]) -> dict | None:
    if target not in panel.index:
        return None
    row = panel.loc[target]
    if pd.isna(row.rt_lmp) or pd.isna(row.archive_spread) or row.rt_conflict or row.da_conflict:
        return None
    controls = []
    for week in CONTROL_WEEKS:
        timestamp = shift_local_week(target, week)
        if timestamp is None or timestamp not in panel.index:
            continue
        local_date = timestamp.tz_convert(TZ).date()
        if local_date in blocked:
            continue
        control = panel.loc[timestamp]
        if pd.isna(control.rt_lmp) or pd.isna(control.archive_spread) or control.rt_conflict or control.da_conflict:
            continue
        controls.append(control)
    if len(controls) < 2:
        return None
    return {
        "rt_anomaly": float(row.rt_lmp - pd.Series([x.rt_lmp for x in controls]).mean()),
        "spread_anomaly": float(row.archive_spread - pd.Series([x.archive_spread for x in controls]).mean()),
        "controls": len(controls),
        "rt": float(row.rt_lmp), "spread": float(row.archive_spread),
    }


def main() -> None:
    config = tomllib.loads((ROOT / "configs/pjm_pilot.toml").read_text())
    reviewed = json.loads((ROOT / "research/reviewed_trips.json").read_text())
    event_run = json.loads((ROOT / "data/curated/trip-response/events.json").read_text())
    notice_run = json.loads((ROOT / "data/curated/trip-response-notification/events.json").read_text())
    output = ROOT / "data/curated/trip-response-timing"
    output.mkdir(parents=True, exist_ok=True)
    rows = []

    for period, (first_day, last_day) in PERIODS.items():
        source_root = ROOT / "data/raw/trip-response" / period
        sources = load_manifest(source_root)
        by_kind: dict[str, list[dict]] = {}
        for source in sources:
            by_kind.setdefault(source["kind"], []).append(source)
        start, end = date.fromisoformat(first_day), date.fromisoformat(last_day)
        panel = hourly_panel(source_root, by_kind, config, start, end)
        candidates = reviewed[period]["candidates"]
        ledger = pd.DataFrame(candidates)
        notice_map = notification_times(source_root, ledger)
        event_ids = {row["event"] for row in event_run[period]["archive"]["events"]}
        notice_ids = {row["event"] for row in notice_run[period]["archive"]["events"]}
        common = event_ids & notice_ids
        blocked = event_days(candidates)
        by_id = {row["event_id"]: row for row in candidates}

        for event_id in sorted(common):
            event = by_id[event_id]
            event_time = pd.Timestamp(event["onset_utc"])
            notification_time = notice_map[event_id]
            for anchor_name, timestamp in (("event", event_time), ("notification", notification_time)):
                base_hour = timestamp.floor("h")
                for offset in OFFSETS:
                    target = base_hour + pd.Timedelta(hours=int(offset))
                    measured = hourly_anomaly(panel, target, blocked)
                    if measured is None:
                        continue
                    rows.append({
                        "period": period, "event_id": event_id, "anchor": anchor_name,
                        "offset_hour": offset, "target_hour_utc": target.isoformat(),
                        "anchor_utc": timestamp.isoformat(), **measured,
                    })

    detail = pd.DataFrame(rows)
    detail.to_csv(output / "event_hour_detail.csv", index=False)
    summary = (detail.groupby(["period", "anchor", "offset_hour"], as_index=False)
               .agg(events=("event_id", "nunique"), mean_rt_anomaly=("rt_anomaly", "mean"),
                    median_rt_anomaly=("rt_anomaly", "median"),
                    mean_spread_anomaly=("spread_anomaly", "mean"),
                    median_spread_anomaly=("spread_anomaly", "median"),
                    positive_spread_share=("spread_anomaly", lambda x: float((x > 0).mean()))))
    summary.to_csv(output / "hourly_summary.csv", index=False)
    md = ["# Hourly PJM price paths around reactor trips",
          "",
          "For each measured trip common to the event-time and notification-time runs, this table compares hourly real-time LMP and RT–DA spread with the mean for the same local weekday/hour in available weeks 1–4 before and after. It excludes adjacent NRC candidate dates and requires at least two control weeks. Values are hourly anomalies in USD/MWh.",
          "",
          "This is an exploratory timing analysis. It does not match on weather/load, establish a causal effect, or prove the notice was publicly visible at its NRC notification time.",
          ""]
    for period in PERIODS:
        md += [f"## {period.title()}", "",
               "| Anchor | Hour offset | Events | Mean RT anomaly | Mean RT–DA spread anomaly | Positive spread share |",
               "| --- | ---: | ---: | ---: | ---: | ---: |"]
        subset = summary[summary.period.eq(period)]
        for row in subset.itertuples():
            md.append(f"| {row.anchor} | {row.offset_hour:+d} | {row.events} | {row.mean_rt_anomaly:+.2f} | {row.mean_spread_anomaly:+.2f} | {row.positive_spread_share:.0%} |")
        md.append("")
    (output / "report.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote hourly event study to {output}")


if __name__ == "__main__":
    main()
