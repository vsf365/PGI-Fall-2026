"""Build a national reactor-status candidate universe from pinned NRC daily files.

Daily power changes locate an interval in which a decline happened. They do
not identify exact onset, public posting time, or planned-versus-forced cause.
"""

from __future__ import annotations

from datetime import date
import hashlib
import json
from pathlib import Path

import pandas as pd

from src.normalize.nrc import normalize_file


ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/nrc/annual"
OUTPUT = ROOT / "data/curated/national-reactors"
PILOT = ROOT / "data/curated/pilot"
YEARS = range(2018, 2024)


def source_for_year(year: int) -> tuple[Path, str]:
    options = sorted(RAW.glob(f"nrc_power_status_{year}_*.txt"))
    if not options:
        raise FileNotFoundError(f"No pinned NRC status file for {year}; run python -m src.ingest.nrc {year}")
    digests = {hashlib.sha256(path.read_bytes()).hexdigest() for path in options}
    if len(digests) != 1:
        raise ValueError(f"Different NRC status vintages for {year}; select one explicitly")
    return options[-1], next(iter(digests))


def low_power_episodes(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for unit_name, group in frame.groupby("unit_name", sort=True):
        current = None
        last_date = None
        last_power = None
        for row in group.itertuples(index=False):
            day = row.report_date.date()
            contiguous = last_date is not None and (day - last_date).days == 1
            if current is not None and (row.power_pct > 20 or not contiguous):
                current["end_report_date"] = last_date.isoformat()
                current["report_days"] = (last_date - date.fromisoformat(current["start_report_date"])).days + 1
                current["next_report_power_pct"] = row.power_pct if contiguous else None
                rows.append(current)
                current = None
            if row.power_pct <= 20:
                if current is None:
                    current = {
                        "unit_name": unit_name,
                        "start_report_date": day.isoformat(),
                        "prior_report_date": last_date.isoformat() if contiguous else "",
                        "prior_power_pct": last_power if contiguous else None,
                        "minimum_power_pct": row.power_pct,
                    }
                else:
                    current["minimum_power_pct"] = min(current["minimum_power_pct"], row.power_pct)
            last_date, last_power = day, row.power_pct
        if current is not None:
            current["end_report_date"] = last_date.isoformat()
            current["report_days"] = (last_date - date.fromisoformat(current["start_report_date"])).days + 1
            current["next_report_power_pct"] = None
            rows.append(current)
    return pd.DataFrame(rows).sort_values(["start_report_date", "unit_name"])


def main() -> None:
    parts = []
    sources = {}
    for year in YEARS:
        path, digest = source_for_year(year)
        rows = normalize_file(path)
        part = pd.DataFrame({
            "report_date": [row["report_date"] for row in rows],
            "unit_name": [row["unit_name"] for row in rows],
            "power_pct": [row["reported_power_pct"] for row in rows],
        })
        part["report_date"] = pd.to_datetime(part.report_date)
        if not part.report_date.dt.year.eq(year).all():
            raise ValueError(f"Status report year mismatch: {year}")
        if part.duplicated(["report_date", "unit_name"]).any():
            raise ValueError(f"Duplicate NRC unit/date observations: {year}")
        sources[str(year)] = {
            "path": str(path.relative_to(ROOT)).replace("\\", "/"),
            "sha256": digest,
            "rows": len(part), "units": int(part.unit_name.nunique()),
            "report_dates": int(part.report_date.nunique()),
        }
        parts.append(part)
    frame = pd.concat(parts, ignore_index=True).sort_values(["unit_name", "report_date"])
    if frame.power_pct.isna().any():
        raise ValueError("Missing NRC status power percentage")
    grouped = frame.groupby("unit_name", sort=False)
    frame["prior_report_date"] = grouped.report_date.shift(1)
    frame["prior_power_pct"] = grouped.power_pct.shift(1)
    consecutive = frame.report_date.sub(frame.prior_report_date).dt.days.eq(1)
    abrupt = frame.loc[consecutive & frame.prior_power_pct.ge(90) & frame.power_pct.le(50)].copy()
    abrupt["drop_pct_points"] = abrupt.prior_power_pct - abrupt.power_pct
    abrupt["fell_to_20pct_or_below"] = abrupt.power_pct.le(20)
    abrupt["report_date"] = abrupt.report_date.dt.date.astype(str)
    abrupt["prior_report_date"] = abrupt.prior_report_date.dt.date.astype(str)
    abrupt = abrupt[["unit_name", "prior_report_date", "report_date", "prior_power_pct",
                     "power_pct", "drop_pct_points", "fell_to_20pct_or_below"]]
    episodes = low_power_episodes(frame[["unit_name", "report_date", "power_pct"]])
    inventory = frame.groupby("unit_name", sort=True).agg(
        first_report_date=("report_date", "min"),
        last_report_date=("report_date", "max"),
        observed_days=("report_date", "size"),
        days_at_20pct_or_below=("power_pct", lambda s: int(s.le(20).sum())),
        days_at_zero=("power_pct", lambda s: int(s.eq(0).sum())),
    ).reset_index()
    inventory["first_report_date"] = inventory.first_report_date.dt.date.astype(str)
    inventory["last_report_date"] = inventory.last_report_date.dt.date.astype(str)
    counts = abrupt.groupby("unit_name").size()
    inventory["abrupt_90_to_50_candidate_days"] = inventory.unit_name.map(counts).fillna(0).astype(int)

    scrams = pd.concat([
        pd.read_csv(PILOT / f"{period}-backfill-final/events.csv", dtype={"docket": str})
        for period in ("development", "validation")
    ], ignore_index=True)
    if scrams.event_id.duplicated().any():
        raise ValueError("Duplicate NRC scram candidate event ID")
    scrams["docket"] = scrams.docket.str.zfill(8)
    scrams = scrams[["event_id", "event_date", "docket", "reactor",
                     "notification_number", "notice_url", "scope", "eligible", "exclusion"]]
    mapped = set(pd.read_csv(
        ROOT / "data/curated/equity-mapping/reactor_universe.csv",
        dtype={"reactor_id": str},
    ).reactor_id)
    docket_inventory = scrams.groupby("docket", sort=True).agg(
        reactor_names=("reactor", lambda s: "; ".join(sorted(set(s)))),
        first_candidate_date=("event_date", "min"),
        last_candidate_date=("event_date", "max"),
        scram_candidate_count=("event_id", "size"),
        existing_pjm_eligible_count=("eligible", "sum"),
        scopes=("scope", lambda s: "; ".join(sorted(set(s)))),
    ).reset_index()
    docket_inventory["in_existing_equity_map"] = docket_inventory.docket.isin(mapped)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    abrupt.sort_values(["report_date", "unit_name"]).to_csv(OUTPUT / "abrupt_power_drops.csv", index=False)
    episodes.to_csv(OUTPUT / "low_power_episodes.csv", index=False)
    inventory.to_csv(OUTPUT / "status_unit_inventory.csv", index=False)
    scrams.sort_values(["event_date", "event_id"]).to_csv(OUTPUT / "national_scram_candidates.csv", index=False)
    docket_inventory.to_csv(OUTPUT / "scram_docket_inventory.csv", index=False)
    summary = {
        "source": "NRC annual Power Reactor Status Reports, current archive retrieval vintage",
        "observation_timestamp_known": False,
        "publication_timestamp_known": False,
        "planned_or_forced_known_from_status": False,
        "status_sources": sources,
        "daily_unit_observations": len(frame),
        "distinct_reported_unit_names": int(frame.unit_name.nunique()),
        "abrupt_90_to_50_candidate_days": len(abrupt),
        "abrupt_90_to_20_candidate_days": int(abrupt.fell_to_20pct_or_below.sum()),
        "low_power_episodes": len(episodes),
        "scram_candidates_in_existing_ledger": len(scrams),
        "distinct_scram_candidate_dockets": len(docket_inventory),
        "scram_candidate_dockets_in_existing_equity_map": int(docket_inventory.in_existing_equity_map.sum()),
        "scram_candidate_dockets_to_map": int((~docket_inventory.in_existing_equity_map).sum()),
        "existing_pjm_eligible_scrams": int(scrams.eligible.sum()),
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "status_sources"}, indent=2))


if __name__ == "__main__":
    main()
