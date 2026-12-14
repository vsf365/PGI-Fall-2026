"""Freeze the reviewed reactor trips that need historical equity exposure mapping."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "data/curated/pilot"
OUTPUT = ROOT / "data/curated/equity-mapping"
SPLITS = {
    "development": PILOT / "development-backfill-final/events.csv",
    "validation": PILOT / "validation-backfill-final/events.csv",
}


def main() -> None:
    reviewed_path = ROOT / "research/reviewed_trips.json"
    reviewed = json.loads(reviewed_path.read_text(encoding="utf-8"))
    frames = []
    hashes = {}
    for period, path in SPLITS.items():
        frame = pd.read_csv(path, dtype={"docket": "string"})
        frame["period"] = period
        eligible = {row["event_id"] for row in reviewed[period]["candidates"] if row["eligible"]}
        frame = frame.loc[frame.event_id.isin(eligible)].copy()
        if set(frame.event_id) != eligible or not (frame.eligible == True).all():  # noqa: E712
            raise ValueError(f"Curated events disagree with reviewed eligible trips: {period}")
        frames.append(frame)
        hashes[period] = hashlib.sha256(path.read_bytes()).hexdigest()

    events = pd.concat(frames, ignore_index=True)
    events["reactor_id"] = events.docket.str.zfill(8)
    events = events[["event_id", "period", "reactor_id", "reactor", "event_date",
                     "onset_utc", "estimated_lost_mw", "notice_url"]].sort_values(
                         ["event_date", "event_id"])
    reactors = events.groupby(["reactor_id", "reactor"], as_index=False).agg(
        event_count=("event_id", "size"), first_event_date=("event_date", "min"),
        last_event_date=("event_date", "max"),
        estimated_lost_mw_min=("estimated_lost_mw", "min"),
        estimated_lost_mw_max=("estimated_lost_mw", "max"),
        event_ids=("event_id", lambda series: ";".join(series)),
    ).sort_values("reactor_id")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    events.to_csv(OUTPUT / "events_to_map.csv", index=False)
    reactors.to_csv(OUTPUT / "reactor_universe.csv", index=False)
    (OUTPUT / "provenance.json").write_text(json.dumps({
        "reviewed_trips_sha256": hashlib.sha256(reviewed_path.read_bytes()).hexdigest(),
        "curated_events_sha256": hashes,
        "event_count": len(events), "reactor_count": len(reactors),
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(events)} events and {len(reactors)} reactors to {OUTPUT}")


if __name__ == "__main__":
    main()
