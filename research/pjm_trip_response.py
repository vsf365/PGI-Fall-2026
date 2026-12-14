"""Estimate descriptive PJM price changes around reviewed historical trips."""

import argparse
from datetime import timedelta
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


PERIODS = {"development": ("2018-01-01", "2023-01-01"),
           "validation": ("2023-01-01", "2024-01-01")}
PRICES = {"archive": ("rt_lmp", "archive_spread", ["rt_conflict", "da_conflict"]),
          "settled": ("settled_rt_lmp", "settled_spread", ["settled_conflict"])}
ZONE = "America/New_York"


def window(onset):
    before = pd.date_range(end=onset.floor("h") - pd.Timedelta(hours=1), periods=6, freq="h")
    after = pd.date_range(start=onset.ceil("h"), periods=6, freq="h")
    return before.append(after)


def event_days(events):
    return {day.date() + timedelta(days=offset) for day in pd.to_datetime(events.event_date)
            for offset in (-1, 0, 1)}


def changes(panel, hours, prices):
    rt, spread, flags = prices
    block = panel.reindex(hours)
    if block[[rt, spread]].isna().any().any() or block[flags].any().any():
        return None
    values = block[[rt, spread]].to_numpy()
    return values[6:].mean(axis=0) - values[:6].mean(axis=0)


def pre_conditions(panel, hours):
    # Use the baseline pilot's physical scales for temperature, dew point and load.
    values = panel.reindex(hours[:6])[["temperature_c", "dewpoint_c", "load_mw"]]
    if values.isna().any().any():
        return None
    return values.mean().to_numpy() / [5, 5, 10000]


def measure(panel, ledger, prices):
    time_column = ledger.attrs.get("event_window_time", "event")
    timestamp_column = {
        "event": "event_time_utc",
        "notification": "notification_time_utc",
    }.get(time_column)
    if timestamp_column is None:
        raise ValueError("event_window_time must be 'event' or 'notification'")
    if timestamp_column not in ledger:
        raise ValueError(f"Ledger is missing {timestamp_column}")
    eligible = ledger["eligible"].astype(bool)
    qualified = ledger.loc[eligible & ledger[timestamp_column].notna()].sort_values(timestamp_column)
    qualified = qualified.copy()
    qualified["window_time_utc"] = qualified[timestamp_column]
    relevant = ledger.loc[~ledger.exclusion.isin(["outside_pjm", "nrc_retracted", "not_a_trip"])]
    blocked_controls = event_days(relevant)
    blocked_cases = event_days(relevant.loc[~eligible | ledger[timestamp_column].isna()])
    rows, skipped = [], {}
    for event in qualified.itertuples():
        hours = window(event.window_time_utc)
        local = hours.tz_convert(ZONE)
        nearby = (qualified.window_time_utc - event.window_time_utc).abs() <= pd.Timedelta(hours=12)
        case = changes(panel, hours, prices)
        if nearby.sum() > 1:
            skipped[event.event_id] = "overlapping trips"
            continue
        if not blocked_cases.isdisjoint(local.date):
            skipped[event.event_id] = "near another excluded candidate"
            continue
        if case is None:
            skipped[event.event_id] = "missing or conflicting case prices"
            continue
        controls, weeks = [], []
        for week in (-4, -3, -2, -1, 1, 2, 3, 4):
            shifted = hours + pd.Timedelta(weeks=week)
            clock = shifted.tz_convert(ZONE)
            if not local.hour.equals(clock.hour) or not blocked_controls.isdisjoint(clock.date):
                continue
            control = changes(panel, shifted, prices)
            if control is not None:
                controls.append(control)
                weeks.append(week)
        if len(controls) < 2:
            skipped[event.event_id] = "fewer than two complete control windows"
            continue
        profile = pre_conditions(panel, hours)
        distances = []
        for index, week in enumerate(weeks):
            other = pre_conditions(panel, hours + pd.Timedelta(weeks=week))
            if profile is not None and other is not None:
                distances.append((np.linalg.norm(profile - other), index))
        adjusted = case - np.mean(controls, axis=0)
        rows.append({"event": event.event_id, "control_week_offsets": weeks,
                     "rt_change": case[0], "spread_change": case[1],
                     "adjusted_rt": adjusted[0], "adjusted_spread": adjusted[1]})
        if len(distances) >= 2:
            closest = [index for _, index in sorted(distances)[:2]]
            sensitivity = case - np.mean([controls[index] for index in closest], axis=0)
            rows[-1]["weather_load_weeks"] = [weeks[index] for index in closest]
            rows[-1]["weather_load_spread"] = sensitivity[1]
    summary = {}
    if rows:
        for column in ("adjusted_rt", "adjusted_spread"):
            values = np.array([row[column] for row in rows])
            summary[column] = {"mean": values.mean(), "median": np.median(values),
                               "positive": int((values > 0).sum())}
            if len(values) > 1:
                leave_one_out = (values.sum() - values) / (len(values) - 1)
                summary[column]["leave_one_out_mean_range"] = [leave_one_out.min(), leave_one_out.max()]
    weather_load = [row["weather_load_spread"] for row in rows if "weather_load_spread" in row]
    if weather_load:
        summary["weather_load_spread"] = {"events": len(weather_load), "mean": np.mean(weather_load),
                                         "median": np.median(weather_load)}
    return {"qualified": len(qualified), "measured": len(rows), "summary": summary,
            "exclusions": skipped, "events": rows}


def analyze(folder, period):
    build = json.loads((folder / "build.json").read_text())
    if build["period"] != period:
        raise ValueError(f"Expected {period} build")
    hashes = {}
    for name in ("panel.csv", "events.csv", "input_manifest.json"):
        with (folder / name).open("rb") as stream:
            hashes[name] = hashlib.file_digest(stream, "sha256").hexdigest()
        if hashes[name] != build["artifacts"][name]:
            raise ValueError(f"Build checksum mismatch for {name}")
    panel = pd.read_csv(folder / "panel.csv", index_col="interval_start_utc", parse_dates=["interval_start_utc"])
    start, end = PERIODS[period]
    expected = pd.date_range(start, end, freq="h", inclusive="left", tz=ZONE).tz_convert("UTC")
    if not panel.index.equals(expected) or not panel.split.eq(period).all():
        raise ValueError("Unexpected delivery hours or split")
    ledger = pd.read_csv(folder / "events.csv", parse_dates=["onset_utc"])
    result = {"input_sha256": hashes, "archive": measure(panel, ledger, PRICES["archive"])}
    if period == "validation":
        result["settled"] = measure(panel, ledger, PRICES["settled"])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for period in PERIODS:
        parser.add_argument(f"--{period}", required=True, type=Path)
    args = parser.parse_args()
    result = {period: analyze(getattr(args, period), period) for period in PERIODS}
    print(json.dumps(result, indent=2, allow_nan=False))
