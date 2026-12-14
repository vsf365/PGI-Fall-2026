"""Rebuild trip estimates from hourly PJM and NOAA snapshots plus the reviewed NRC ledger."""

import argparse
from collections import defaultdict
from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path
import re
import tomllib

import pandas as pd
import requests

from research.pjm_trip_response import PERIODS, PRICES, measure
from research.trip_report import ROOT, render
from src.ingest import pjm
from src.ingest.pilot import _now, fetch, load_manifest, market_chunks, pin, write_json
from src.labels.pjm_events import notice_timestamps
from src.normalize.pjm_panel import hourly_panel


def collect(root, config, period):
    start, end = map(date.fromisoformat, PERIODS[period])
    sources = load_manifest(root)
    cache = root / "completed_queries.json"
    complete = json.loads(cache.read_text()) if cache.exists() else {}
    known = {s["id"] for s in sources}
    feeds = {"da": "da_hrl_lmps", "rt": "rt_hrl_lmps", "load": "hrl_load_metered"}
    if period == "validation":
        feeds["settled"] = "rt_da_monthly_lmps"
    for kind, feed in feeds.items():
        filters = {"type": "ZONE"}
        if kind == "load":
            filters = {"load_area": "RTO"}
        if kind == "settled":
            filters = {"pnode_id": "1"}
        days = 60 if kind in ("da", "rt") else 180
        for first, last in market_chunks(start, end, "America/New_York", days, date.today()):
            stop = last + timedelta(minutes=59, seconds=59)
            interval = f"{first:%Y-%m-%d %H:%M:%S} to {stop:%Y-%m-%d %H:%M:%S}"
            key = f"{feed} {interval}"
            if complete.get(key) and known.issuperset(complete[key]):
                continue
            query = {"datetime_beginning_utc": interval, "download": "true", "format": "json", **filters}
            pages = []
            rows = pjm._paginated_fetch(feed, query, try_archived_fallback=False,
                                        on_page=lambda r: pages.append((r.content, r.url, _now())))
            if not rows:
                raise ValueError(f"Empty download for {key}")
            complete[key] = [pin(root, kind, body, ".json", url, when, feed=feed)["id"]
                             for body, url, when in pages]
            write_json(cache, complete)
    weather = {(s["metadata"]["year"], s["metadata"]["station"]) for s in sources if s["kind"] == "weather"}
    needed = {(y, station) for y in range(start.year, end.year + 1) for station in config["weather"]["stations"]}
    if not weather.issuperset(needed):
        fetch(root, config, start, end, "weather")


def notification_times(root, ledger):
    """Fetch and pin NRC notices, returning verified UTC notification times."""
    parsed = {}
    for source in load_manifest(root):
        if source["kind"] == "nrc_notice":
            parsed.update(notice_timestamps((root / source["path"]).read_bytes()))

    result = {}
    base = "https://www.nrc.gov/reading-rm/doc-collections/event-status/event"
    for row in ledger.loc[ledger.eligible].itertuples():
        match = re.search(r"#en(\d+)", str(row.notice_url), re.I)
        if not match:
            raise ValueError(f"Cannot identify NRC event number from notice URL for {row.event_id}")
        number = match[1]
        if number not in parsed:
            event_day = pd.Timestamp(row.event_date).date()
            urls = [str(row.notice_url).split("#", 1)[0],
                    f"{base}/{event_day.year}/{event_day:%Y%m%d}en"]
            found = False
            for url in dict.fromkeys(urls):
                response = requests.get(url, timeout=60)
                if not response.ok:
                    continue
                page_times = notice_timestamps(response.content)
                if number not in page_times:
                    continue
                pin(root, "nrc_notice", response.content, ".html", response.url, _now(),
                    event_id=row.event_id)
                parsed.update(page_times)
                found = True
                break
            if not found:
                raise ValueError(f"Could not retrieve NRC notification timestamp for {row.event_id} (event {number})")
        result[row.event_id] = parsed[number]
    return result


def rebuild(root, config, period, review):
    sources = defaultdict(list)
    for source in load_manifest(root):
        sources[source["kind"]].append(source)
    required = {"da", "rt", "load", "weather"}
    if period == "validation":
        required.add("settled")
    missing = required - sources.keys()
    if missing:
        raise ValueError(f"{root} is missing source groups {sorted(missing)}")
    start, end = map(date.fromisoformat, PERIODS[period])
    panel = hourly_panel(root, sources, config, start, end)
    ledger = pd.DataFrame(review["candidates"])
    # Keep the legacy field usable while accepting explicitly separated source times.
    if "event_time_utc" not in ledger:
        ledger["event_time_utc"] = ledger.get("onset_utc", "")
    for column in ("event_time_utc", "notification_time_utc"):
        if column not in ledger:
            ledger[column] = ""
        ledger[column] = pd.to_datetime(ledger[column].replace("", pd.NA), utc=True, format="mixed")
    selected = config["study"].get("event_window_time", "event")
    if selected not in {"event", "notification"}:
        raise ValueError("study.event_window_time must be 'event' or 'notification'")
    if selected == "notification":
        fetched = notification_times(root, ledger)
        for index, row in ledger.iterrows():
            if row.eligible and pd.isna(row.notification_time_utc):
                ledger.at[index, "notification_time_utc"] = fetched[row.event_id]
    ledger.attrs["event_window_time"] = selected
    selected_column = "event_time_utc" if selected == "event" else "notification_time_utc"
    missing_time = ledger.eligible & ledger[selected_column].isna()
    if missing_time.any():
        missing_ids = ledger.loc[missing_time, "event_id"].tolist()
        raise ValueError(f"Eligible events lack {selected_column}: {missing_ids}")
    result = {"event_window_time": selected,
              "archive": measure(panel, ledger, PRICES["archive"])}
    if period == "validation":
        result["settled"] = measure(panel, ledger, PRICES["settled"])
    return result


def compare(actual, expected, path="results"):
    """Check all IDs, selections, exclusions and estimates, allowing float roundoff."""
    if isinstance(expected, dict):
        if actual.keys() != expected.keys():
            raise ValueError(f"Different fields at {path}")
        for k, v in expected.items():
            compare(actual[k], v, f"{path}.{k}")
    elif isinstance(expected, list):
        if len(actual) != len(expected):
            raise ValueError(f"Different length at {path}")
        for i, (a, b) in enumerate(zip(actual, expected)):
            compare(a, b, f"{path}[{i}]")
    elif isinstance(expected, float):
        if not math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-8):
            raise ValueError(f"Source result differs at {path}: {actual} vs {expected}")
    elif actual != expected:
        raise ValueError(f"Source result differs at {path}: {actual} vs {expected}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshots", nargs=2, type=Path, metavar=("DEVELOPMENT", "VALIDATION"),
                        help="Use two existing pinned input directories offline")
    parser.add_argument("--cache", type=Path, default=ROOT / "data/raw/trip-response")
    parser.add_argument("--output", type=Path,
                        help="Output directory (defaults to a mode-specific curated folder)")
    args = parser.parse_args()
    config = tomllib.loads((ROOT / "configs/pjm_pilot.toml").read_text())
    mode = config["study"].get("event_window_time", "event")
    if mode not in {"event", "notification"}:
        raise ValueError("study.event_window_time must be 'event' or 'notification'")
    output = args.output or ROOT / "data/curated" / (
        "trip-response" if mode == "event" else "trip-response-notification")
    reviewed = json.loads((ROOT / "research/reviewed_trips.json").read_text())
    results = {}
    manifests = {}
    for i, period in enumerate(PERIODS):
        root = args.snapshots[i] if args.snapshots else args.cache / period
        if not args.snapshots:
            collect(root, config, period)
        print(f"Rebuilding {period} from {root}", flush=True)
        results[period] = rebuild(root, config, period, reviewed[period])
        manifests[period] = hashlib.sha256((root / "inputs.json").read_bytes()).hexdigest()
    provenance = {
        "source_manifest_sha256": manifests,
        "reviewed_trips_sha256": hashlib.sha256((ROOT / "research/reviewed_trips.json").read_bytes()).hexdigest(),
        "config_sha256": hashlib.sha256((ROOT / "configs/pjm_pilot.toml").read_bytes()).hexdigest(),
    }
    if mode == "event":
        reference = json.loads((ROOT / "reports/pjm_trip_response.json").read_text())
        for period in PERIODS:
            reference[period].pop("input_sha256")
            reference[period]["event_window_time"] = mode
        try:
            compare(results, reference)
        except ValueError:
            write_json(output / "source-difference/events.json", results)
            write_json(output / "source-difference/provenance.json", provenance)
            raise
    write_json(output / "events.json", results)
    write_json(output / "provenance.json", provenance)
    (output / "report.md").write_text(render(results))
    if mode == "event":
        print(f"All event estimates and control selections reproduced. Report in {output}")
    else:
        print(f"Notification-time analysis complete. Report in {output}")


if __name__ == "__main__":
    main()
