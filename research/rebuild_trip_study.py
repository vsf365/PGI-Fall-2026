"""Rebuild trip estimates from hourly PJM and NOAA snapshots plus the reviewed NRC ledger."""

import argparse
from collections import defaultdict
from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path
import tomllib

import pandas as pd

from research.pjm_trip_response import PERIODS, PRICES, measure
from research.trip_report import ROOT, render
from src.ingest import pjm
from src.ingest.pilot import _now, fetch, load_manifest, market_chunks, pin, write_json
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
    ledger["onset_utc"] = pd.to_datetime(ledger.onset_utc, utc=True, format="mixed")
    result = {"archive": measure(panel, ledger, PRICES["archive"])}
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
    parser.add_argument("--output", type=Path, default=ROOT / "data/curated/trip-response")
    args = parser.parse_args()
    config = tomllib.loads((ROOT / "configs/pjm_pilot.toml").read_text())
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
    reference = json.loads((ROOT / "reports/pjm_trip_response.json").read_text())
    for period in PERIODS:
        reference[period].pop("input_sha256")
    try:
        compare(results, reference)
    except ValueError:
        write_json(args.output / "source-difference/events.json", results)
        write_json(args.output / "source-difference/provenance.json", provenance)
        raise
    write_json(args.output / "events.json", results)
    write_json(args.output / "provenance.json", provenance)
    (args.output / "report.md").write_text(render(results))
    print(f"All event estimates and control selections reproduced. Report in {args.output}")


if __name__ == "__main__":
    main()
