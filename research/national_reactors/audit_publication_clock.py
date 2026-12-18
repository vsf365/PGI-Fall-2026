"""Audit distinct event, NRC receipt, and first-public clocks for national scrams.

Run `python -m research.national_reactors.audit_publication_clock`. The audit
uses the reviewed, pinned national NRC daily pages and runs fully offline.

The NRC's Notification Date/Time is the agency receipt clock. Neither the
report URL's date nor our retrieval time is a first-public timestamp.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import re

from bs4 import BeautifulSoup
import pandas as pd

from src.labels.pjm_events import notice_timestamps


ROOT = Path(__file__).resolve().parents[2]
CANDIDATES = ROOT / "data/curated/national-reactors/national_scram_candidates.csv"
PILOT = ROOT / "data/curated/pilot"
EXISTING = ROOT / "data/curated/equity-event-study/notices.csv"
REVIEW = ROOT / "data/curated/national-reactors/national_scram_notice_review.csv"
OUT = ROOT / "data/curated/national-reactors/publication_clock_audit.csv"
SUMMARY = ROOT / "data/curated/national-reactors/publication_clock_summary.json"
BASE = "https://www.nrc.gov/documents-reports/document-collections/events-reports-associated-with/event-notification-reports"
FIELDS = [
    "event_id", "scope", "reactor", "docket", "nrc_event_number", "event_date",
    "physical_onset_utc", "nrc_reported_event_utc", "nrc_receipt_utc", "first_public_utc",
    "first_public_verified", "receipt_evidence", "report_url", "report_url_date",
    "report_date_before_receipt_date", "snapshot_sha256", "snapshot_retrieved_at_utc",
    "snapshot_source", "snapshot_path", "last_update_date", "revision_imported_date",
    "receipt_to_public_lower_bound_hours", "audit_status", "audit_note",
]


def canonical(url: str) -> str:
    match = re.search(r"/(20\d{2})/(\d{8})en(?:\.html)?(?:#.*)?$", url)
    if not match:
        raise ValueError(f"Unrecognized NRC URL: {url}")
    return f"{BASE}/{match[1]}/{match[2]}en"


def page_blocks(raw: bytes) -> dict[str, str]:
    text = " ".join(BeautifulSoup(raw, "html.parser").get_text(" ", strip=True).split())
    parts = re.split(r"\b(?:Power Reactor|Agreement State|Part 21|Non-Agreement State)?\s*Event Number\s*:\s*(\d+)\b", text, flags=re.I)
    return dict(zip(parts[1::2], parts[2::2]))


def existing_snapshots() -> dict[str, tuple[bytes, str, str, str]]:
    result = {}
    for period in ("development", "validation"):
        base = ROOT / "data/raw/trip-response" / period
        manifest = json.loads((base / "inputs.json").read_text(encoding="utf-8"))
        for item in manifest["sources"]:
            if item["kind"] != "nrc_notice":
                continue
            event_id = item["metadata"].get("event_id", "")
            raw = (base / item["path"]).read_bytes()
            result[event_id] = (raw, item["retrieved_at"], item["source"], "trip-response pinned snapshot")
    return result


def main() -> None:
    with CANDIDATES.open(newline="", encoding="utf-8") as stream:
        candidates = list(csv.DictReader(stream))
    with EXISTING.open(newline="", encoding="utf-8") as stream:
        existing = {r["event_id"]: r for r in csv.DictReader(stream)}
    with REVIEW.open(newline="", encoding="utf-8") as stream:
        reviewed = {r["event_id"]: r for r in csv.DictReader(stream)}
    ledgers = {}
    for period in ("development", "validation"):
        with (PILOT / f"{period}-backfill-final/events.csv").open(newline="", encoding="utf-8") as stream:
            ledgers.update({r["event_id"]: r for r in csv.DictReader(stream)})
    snapshots = existing_snapshots()
    for event_id, review in reviewed.items():
        path = ROOT / review["snapshot_path"]
        if not path.exists():
            raise FileNotFoundError(f"Reviewed NRC snapshot missing for {event_id}: {path}")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != review["snapshot_sha256"]:
            raise ValueError(f"Reviewed NRC snapshot checksum differs for {event_id}")
        snapshots[event_id] = (raw, review["snapshot_retrieved_utc"], review["matched_report_url"], "national notice review")
    rows = []
    for event in candidates:
        event_id = event["event_id"]
        number = str(event["notification_number"])
        ledger = ledgers[event_id]
        review = reviewed.get(event_id, {})
        source = snapshots.get(event_id)
        receipt = ""
        digest = retrieved = source_url = kind = last = revision = ""
        status = "no_snapshot"
        note = "NRC source has not been pinned."
        if source:
            raw, retrieved, source_url, kind = source
            digest = hashlib.sha256(raw).hexdigest()
            blocks = page_blocks(raw)
            times = notice_timestamps(raw)
            if number not in blocks:
                status, note = "event_not_in_report", "NRC report snapshot lacks the requested event number; report URL may be stale."
            elif number not in times:
                status, note = "receipt_parse_failed", "Event block exists, but Notification Date/Time could not be parsed."
            else:
                receipt = times[number].isoformat()
                body = blocks[number]
                match = re.search(r"\bLast Update Date\s*:\s*(\d{1,2}/\d{1,2}/\d{4})", body, re.I)
                last = match[1] if match else ""
                match = re.search(r"\bEN Revision Imported Date\s*:\s*(\d{1,2}/\d{1,2}/\d{4})", body, re.I)
                revision = match[1] if match else ""
                status, note = "receipt_verified_public_unverified", "Notification Date/Time is NRC receipt, not first public availability."
        report_url = review.get("matched_report_url", "") or canonical(event["notice_url"])
        report_date = review.get("matched_report_date", "")
        before = bool(receipt and report_date < pd.Timestamp(receipt).date().isoformat())
        if before:
            note += " Report-page date precedes NRC receipt date; it cannot date this event's first publication."
        if revision:
            note += " Snapshot contains a later revision."
        old = existing.get(event_id)
        if review.get("nrc_received_utc") and receipt:
            if pd.Timestamp(receipt) != pd.Timestamp(review["nrc_received_utc"]):
                raise ValueError(f"NRC receipt differs from national notice review for {event_id}")
        if old and receipt and old["notification_utc"]:
            if pd.Timestamp(receipt) != pd.Timestamp(old["notification_utc"]):
                raise ValueError(f"NRC receipt differs from existing audit for {event_id}")
        rows.append({
            "event_id": event_id, "scope": event["scope"], "reactor": event["reactor"],
            "docket": event["docket"], "nrc_event_number": number, "event_date": event["event_date"],
            "physical_onset_utc": review.get("reviewed_physical_onset_utc", "") or ledger["onset_utc"],
            "nrc_reported_event_utc": review.get("notice_event_header_utc", ""),
            "nrc_receipt_utc": receipt,
            "first_public_utc": "", "first_public_verified": False,
            "receipt_evidence": "NRC Event Notification Report Notification Date/Time fields" if receipt else "",
            "report_url": report_url, "report_url_date": report_date,
            "report_date_before_receipt_date": before, "snapshot_sha256": digest,
            "snapshot_retrieved_at_utc": retrieved, "snapshot_source": kind,
            "snapshot_path": review.get("snapshot_path", ""),
            "last_update_date": last, "revision_imported_date": revision,
            "receipt_to_public_lower_bound_hours": "", "audit_status": status, "audit_note": note,
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    counts = pd.DataFrame(rows).groupby(["scope", "audit_status"]).size().to_dict()
    summary = {"candidate_events": len(rows), "existing_40_receipt_crosschecked": len(existing),
               "nrc_receipts_verified": sum(bool(r["nrc_receipt_utc"]) for r in rows),
               "first_public_timestamps_verified": 0, "report_dates_before_receipt_date": sum(r["report_date_before_receipt_date"] for r in rows),
               "by_scope_status": {f"{a}|{b}": int(n) for (a, b), n in counts.items()},
               "method": "First public posting is never inferred from NRC receipt, report URL date, or current snapshot retrieval."}
    SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
