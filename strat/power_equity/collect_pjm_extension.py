"""Pin 2024–2026 PJM-RTO day-ahead snapshots for the equity-signal test."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import time

import pandas as pd
import requests

from configs.config import PJM_API_KEY


ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/power-equity/pjm"
MANIFEST = ROOT / "data/manifests/power_equity_pjm.json"
URL = "https://api.pjm.com/api/v1/da_hrl_lmps"


def windows():
    for year in (2024,):
        for month in (1, 3, 5, 7, 9):
            start = datetime(year, month, 1)
            end = datetime(year, month + 2, 1)
            yield start, end, "type", "ZONE"
        # The PJM two-year archive boundary currently falls within Dec 17.
        # Query the later hours separately; the 12–17 local signal is complete.
        yield datetime(2024, 11, 1), datetime(2024, 12, 17), "type", "ZONE"
        yield datetime(2024, 12, 17, 6), datetime(2025, 1, 1), "pnode_id", 1
    yield datetime(2025, 1, 1), datetime(2026, 1, 1), "pnode_id", 1
    yield datetime(2026, 1, 1), datetime(2026, 12, 3), "pnode_id", 1


def main() -> None:
    if not PJM_API_KEY or PJM_API_KEY.startswith("PASTE_"):
        raise ValueError("PJM_API_KEY is not configured")
    RAW.mkdir(parents=True, exist_ok=True)
    cache = {}
    for path in RAW.glob("*.json"):
        payload = json.loads(path.read_text())
        spec = payload.get("searchSpecification", {})
        filters = {k: v for item in spec.get("filters", []) for k, v in item.items()}
        key = (filters.get("datetime_beginning_utc"), filters.get("type", filters.get("pnode_id")),
               int(spec.get("startRow", 1)))
        cache[key] = (path, payload)
    entries = []
    rows = []
    last_request = 0.0
    for start, end, filter_name, filter_value in windows():
        page = 1
        start_row = 1
        while True:
            params = {
                "datetime_beginning_utc": f"{start:%Y-%m-%d %H:%M:%S} to {end - timedelta(seconds=1):%Y-%m-%d %H:%M:%S}",
                filter_name: filter_value, "startRow": start_row, "rowCount": 50000,
            }
            key = (params["datetime_beginning_utc"], filter_value, start_row)
            if key in cache:
                path, payload = cache[key]
                body = path.read_bytes()
                requested_url = requests.Request("GET", URL, params=params).prepare().url
                retrieved = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
            else:
                remaining = 11 - (time.monotonic() - last_request)
                if remaining > 0:
                    time.sleep(remaining)
                response = requests.get(URL, params=params,
                                        headers={"Ocp-Apim-Subscription-Key": PJM_API_KEY}, timeout=120)
                last_request = time.monotonic()
                response.raise_for_status()
                body = response.content
                payload = response.json()
                path = RAW / f"{hashlib.sha256(body).hexdigest()}.json"
                if not path.exists():
                    path.write_bytes(body)
                requested_url = response.url
                retrieved = datetime.now(timezone.utc).isoformat()
            digest = hashlib.sha256(body).hexdigest()
            items = payload.get("items")
            if not isinstance(items, list):
                raise ValueError(f"No PJM items for {start} page {page}")
            entries.append({"url": requested_url, "retrieved_at_utc": retrieved,
                            "snapshot_path": path.relative_to(ROOT).as_posix(), "sha256": digest,
                            "total_rows": payload.get("totalRows"), "page_rows": len(items)})
            rows.extend(item for item in items if str(item.get("pnode_id")) == "1")
            print(f"{start:%Y-%m} page {page}: {len(items)} rows, {len(rows)} RTO rows", flush=True)
            start_row += len(items)
            if len(items) == 0 or start_row > int(payload["totalRows"]):
                break
            page += 1
    frame = pd.DataFrame(rows)
    if frame.empty or frame.pnode_name.str.upper().ne("PJM-RTO").any():
        raise ValueError("Missing or mismatched PJM-RTO rows")
    frame["interval_start_utc"] = pd.to_datetime(frame.datetime_beginning_utc, utc=True)
    frame["local_date"] = frame.interval_start_utc.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    frame["local_hour"] = frame.interval_start_utc.dt.tz_convert("America/New_York").dt.hour
    frame = frame[frame.local_date.between("2024-01-01", "2026-12-02")]
    frame["version_nbr"] = pd.to_numeric(frame.version_nbr, errors="coerce")
    frame["row_is_current"] = frame.row_is_current.astype(str).str.lower().isin(["true", "1"])
    frame = frame.sort_values(["interval_start_utc", "row_is_current", "version_nbr"])
    frame = frame.drop_duplicates("interval_start_utc", keep="last")
    out = ROOT / "data/curated/power-equity/pjm_da_2024_2026.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    frame[["interval_start_utc", "local_date", "local_hour", "total_lmp_da"]].to_csv(out, index=False)
    MANIFEST.write_text(json.dumps({"feed": "da_hrl_lmps", "node_id": 1,
                                    "curated_path": out.relative_to(ROOT).as_posix(),
                                    "curated_sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
                                    "snapshots": entries}, indent=2) + "\n")
    print(f"Saved {len(frame)} hourly RTO prices", flush=True)


if __name__ == "__main__":
    main()
