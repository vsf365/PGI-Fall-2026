"""Combine pinned NRC notice audits without equating receipt and publication."""

from __future__ import annotations

import json
from pathlib import Path
import re

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "research/equity_event_study"
OUTPUT = ROOT / "data/curated/equity-event-study"
EVENTS = ROOT / "data/curated/equity-mapping/events_to_map.csv"
PARTS = (SOURCE / "notices_exelon.csv", SOURCE / "notices_other.csv")


def report_date(url: str) -> str:
    match = re.search(r"/(\d{8})en(?:\.html)?(?:#|$)", url)
    if not match:
        raise ValueError(f"Cannot read NRC report date from {url}")
    return pd.Timestamp(match[1]).date().isoformat()


def main() -> None:
    events = pd.read_csv(EVENTS, dtype={"reactor_id": str})
    frames = [pd.read_csv(path, dtype=str).fillna("") for path in PARTS]
    audit = pd.concat(frames, ignore_index=True)
    if audit.event_id.duplicated().any() or set(audit.event_id) != set(events.event_id):
        raise ValueError("Notice audit must contain each eligible event exactly once")
    merged = events.merge(audit, on="event_id", validate="one_to_one", suffixes=("", "_audit"))
    if not merged.notice_url.eq(merged.notice_url_audit).all():
        raise ValueError("Notice audit URL disagrees with event universe")
    notification = pd.to_datetime(merged.notification_utc, utc=True, errors="raise")
    onset = pd.to_datetime(merged.onset_utc, utc=True, errors="raise")
    if notification.isna().any() or (notification < onset).any():
        raise ValueError("Missing or pre-onset NRC receipt timestamp")
    rows = pd.DataFrame({
        "event_id": merged.event_id,
        "reactor_id": merged.reactor_id,
        "reactor": merged.reactor,
        "onset_utc": onset.dt.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "notification_utc": notification.dt.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "notification_et": notification.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "onset_to_receipt_hours": (notification - onset).dt.total_seconds() / 3600,
        # The legacy ledger URL can point to a different dated report page.
        # Use the date of the pinned page that was actually audited.
        "nrc_report_date": merged.report_date,
        "ledger_url_date": merged.notice_url.map(report_date),
        "notice_url": merged.notice_url,
        "audited_source_url": merged.source_url.replace("", pd.NA).fillna(merged.notice_url),
        "audited_source_id": merged.source_id.fillna(""),
        "notice_snapshot_sha256": merged.notice_snapshot_sha256.fillna(""),
        "audit_retrieved_at_utc": merged.pinned_retrieved_at.fillna(merged.notice_retrieved_at_utc),
        "revision_imported_date": merged.revision_imported_date.fillna(""),
        "public_posted_utc": merged.public_posted_utc,
        "earliest_other_public_utc": merged.earliest_other_public_utc,
        "confounder_flag": merged.confounder_flag,
        "source_evidence": merged.source_evidence,
    })
    local_receipt_date = notification.dt.tz_convert("America/New_York").dt.date.astype(str)
    rows["report_date_before_receipt_date"] = rows.nrc_report_date.lt(local_receipt_date)
    rows["publication_verified"] = rows.public_posted_utc.ne("") | rows.earliest_other_public_utc.ne("")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rows.sort_values("event_id").to_csv(OUTPUT / "notices.csv", index=False)
    qa = {
        "events": len(rows),
        "nrc_receipt_times_parsed": int(notification.notna().sum()),
        "public_posting_or_other_source_verified": int(rows.publication_verified.sum()),
        "report_date_before_receipt_date": int(rows.report_date_before_receipt_date.sum()),
        "ledger_url_date_disagrees_with_audited_page": int(rows.ledger_url_date.ne(rows.nrc_report_date).sum()),
        "receipt_delay_hours_median": float(rows.onset_to_receipt_hours.median()),
        "receipt_delay_hours_min": float(rows.onset_to_receipt_hours.min()),
        "receipt_delay_hours_max": float(rows.onset_to_receipt_hours.max()),
    }
    (OUTPUT / "notice_qa.json").write_text(json.dumps(qa, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(qa, indent=2))


if __name__ == "__main__":
    main()
