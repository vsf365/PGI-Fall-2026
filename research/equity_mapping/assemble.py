"""Combine reviewed agent mapping rows and audit event-date equity coverage."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.market_mapping.exposure import EXPOSURE_FIELDS, get_exposure, validate_exposures


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "research/equity_mapping"
OUTPUT = ROOT / "data/curated/equity-mapping"
PARTS = (SOURCE / "exelon_sites.csv", SOURCE / "other_sites.csv")


def main() -> None:
    if not all(path.exists() for path in PARTS):
        missing = [str(path) for path in PARTS if not path.exists()]
        raise FileNotFoundError(f"Agent mapping file(s) missing: {missing}")
    frames = []
    for path in PARTS:
        frame = pd.read_csv(path, dtype=str).fillna("")
        if set(frame.columns) != set(EXPOSURE_FIELDS):
            raise ValueError(f"{path} does not match exposure template fields")
        frames.append(frame[list(EXPOSURE_FIELDS)])
    mapping = pd.concat(frames, ignore_index=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    mapping.to_csv(OUTPUT / "exposures.csv", index=False)

    issues = validate_exposures(mapping)
    extra_issues = []
    for index, row in mapping.iterrows():
        if row.review_status != "reviewed":
            continue
        for field in ("valid_from", "announced_at", "effective_at", "last_reviewed_at"):
            if not row[field]:
                extra_issues.append({"row": index, "exposure_id": row.exposure_id,
                                     "reactor_id": row.reactor_id, "issue": "missing_reviewed_time",
                                     "detail": field})
        if row.ticker:
            for field in ("issuer_id", "security_id", "exchange", "security_type"):
                if not row[field]:
                    extra_issues.append({"row": index, "exposure_id": row.exposure_id,
                                         "reactor_id": row.reactor_id, "issue": "missing_security_identity",
                                         "detail": field})
    if extra_issues:
        issues = pd.concat([issues, pd.DataFrame(extra_issues)], ignore_index=True)
    issues.to_csv(OUTPUT / "mapping_exceptions.csv", index=False)
    events = pd.read_csv(OUTPUT / "events_to_map.csv", dtype={"reactor_id": str})
    coverage = []
    for event in events.itertuples():
        active = get_exposure(mapping, event.reactor_id, event.onset_utc)
        public = active[(active.ticker.notna()) & active.ticker.ne("")]
        private = active[active.mapping_confidence.eq("no_public_security")]
        owners = active[active.entity_role.isin(["direct_owner", "co_owner"])]
        owner_count = len(owners)
        owner_share = pd.to_numeric(owners.ownership_pct, errors="coerce")
        owner_total = float(owner_share.sum()) if owner_count and owner_share.notna().all() else None
        coverage.append({
            "event_id": event.event_id, "reactor_id": event.reactor_id,
            "event_date": event.event_date, "reviewed_rows": len(active),
            "direct_owner_rows": owner_count,
            "direct_owner_pct_total": owner_total,
            "public_tickers": ";".join(sorted(public.ticker.unique())),
            "explicit_no_public_security": bool(len(private)),
            "status": "ownership_unresolved" if owner_total is None or abs(owner_total - 100) > 0.01 else
                      "public_mapped" if len(public) else
                      "no_public_security" if len(private) else "unresolved",
        })
    covered = pd.DataFrame(coverage)
    covered.to_csv(OUTPUT / "event_coverage.csv", index=False)
    summary = {
        "mapping_rows": len(mapping), "reviewed_rows": int(mapping.review_status.eq("reviewed").sum()),
        "mapped_reactors": int(mapping.reactor_id.nunique()),
        "universe_reactors": int(events.reactor_id.nunique()),
        "validation_exceptions": len(issues),
        "event_status_counts": covered.status.value_counts().to_dict(),
    }
    (OUTPUT / "qa.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
