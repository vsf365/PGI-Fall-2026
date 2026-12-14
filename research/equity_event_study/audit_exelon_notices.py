"""Audit NRC notification receipt versus event onset for mapped Exelon sites.

Pinned NRC HTML has no verified first-public-posting timestamp. Never fill
public_posted_utc from Notification Time or the 2026 retrieval timestamp.
"""

import csv
import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from src.labels.pjm_events import notice_timestamps


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("notices_exelon.csv")
TRIP_ROOT = ROOT / "data/raw/trip-response"
REVIEWED = json.loads((ROOT / "research/reviewed_trips.json").read_text())


def notice_block(raw: bytes, number: str) -> str:
    text = " ".join(BeautifulSoup(raw, "html.parser").get_text(" ", strip=True).split())
    parts = re.split(r"\b(?:Power Reactor|Agreement State|Part 21) Event Number\s*:\s*(\d+)\b", text, flags=re.I)
    for candidate, body in zip(parts[1::2], parts[2::2]):
        if candidate == number:
            return body
    raise ValueError(f"Event number {number} missing from pinned HTML")


def field(body: str, label: str, pattern: str) -> str:
    match = re.search(rf"\b{label}\s*:\s*({pattern})", body, re.I)
    return match.group(1) if match else ""


def report_dates(raw: bytes, url: str) -> tuple[str, str]:
    """Return the report's URL date and separately its displayed title date."""
    url_match = re.search(r"/(\d{8})en(?:\.html)?", url, re.I)
    if url_match is None:
        raise ValueError(f"No dated NRC report URL: {url}")
    url_date = datetime.strptime(url_match.group(1), "%Y%m%d").date().isoformat()
    heading = BeautifulSoup(raw, "html.parser").find("h1")
    if heading is None:
        raise ValueError(f"No NRC report heading: {url}")
    title_match = re.search(r"Event Notification Report for ([A-Za-z]+ \d{1,2}, \d{4})",
                            heading.get_text(" ", strip=True), re.I)
    if title_match is None:
        raise ValueError(f"Unrecognized NRC report heading: {url}")
    title_date = datetime.strptime(title_match.group(1), "%B %d, %Y").date().isoformat()
    return url_date, title_date


def main() -> None:
    mapping = pd.read_csv(ROOT / "research/equity_mapping/exelon_sites.csv", dtype=str).fillna("")
    dockets = set(mapping.reactor_id)
    pilot = ROOT / "data/curated/pilot"
    events = pd.concat([pd.read_csv(pilot / folder / "events.csv", dtype={"docket": str})
                        for folder in ("development-backfill-final", "validation-backfill-final")])
    events = events.loc[events.eligible.eq(True) & events.docket.isin(dockets)]
    lookup = {event.event_id: event for event in events.itertuples()}

    columns = ["event_id", "docket", "reactor", "event_date", "onset_utc", "notice_url",
               "report_date", "report_title_date",
               "notice_number", "nrc_notification_date_raw", "nrc_notification_time_raw",
               "nrc_event_date_raw", "nrc_event_time_raw", "nrc_last_update_date_raw",
               "notification_utc", "notification_minus_onset_minutes", "source_evidence",
               "notice_snapshot_sha256", "notice_retrieved_at_utc", "public_posted_utc",
               "earliest_other_public_utc", "confounder_flag", "notes"]
    rows = []
    for period in ("development", "validation"):
        manifest = json.loads((TRIP_ROOT / period / "inputs.json").read_text())["sources"]
        notices = {entry.get("metadata", {}).get("event_id"): entry for entry in manifest
                   if entry["kind"] == "nrc_notice"}
        for event in REVIEWED[period]["candidates"]:
            event_id = event["event_id"]
            if event_id not in lookup:
                continue
            source = notices.get(event_id)
            if source is None:
                raise ValueError(f"No pinned NRC notice for {event_id}")
            raw = (TRIP_ROOT / period / source["path"]).read_bytes()
            number_match = re.search(r"#en(\d+)", event["notice_url"], re.I)
            if number_match is None:
                raise ValueError(f"No NRC event number in {event_id} URL")
            number = number_match.group(1)
            body = notice_block(raw, number)
            report_date, report_title_date = report_dates(raw, event["notice_url"])
            notification = notice_timestamps(raw).get(number)
            if notification is None:
                raise ValueError(f"No parsed NRC notification time for {event_id}")
            onset = pd.Timestamp(event["onset_utc"]).tz_convert("UTC")
            event_row = lookup[event_id]
            notes = ("NRC Notification Time is agency receipt, not verified public posting. "
                     "Report URL/title date and Last Update Date provide no public-posting clock. "
                     "Pinned retrieval in 2026 is not historical publication.")
            if event_id == "2018:32":
                notes += (" NRC Event Time header is 00:00 CDT placeholder; narrative states "
                          "September 26 at 1908 CDT, matching reviewed onset.")
            elif event_id == "2018:33":
                notes += (" NRC Event Time header is 00:00 EDT placeholder; narrative states "
                          "September 30 at 1130 EDT, matching reviewed onset.")
            rows.append({"event_id": event_id, "docket": event_row.docket,
                         "reactor": event_row.reactor, "event_date": event["event_date"],
                         "onset_utc": onset.isoformat(), "notice_url": event["notice_url"],
                         "report_date": report_date, "report_title_date": report_title_date,
                         "notice_number": number,
                         "nrc_notification_date_raw": field(body, "Notification Date", r"\d{1,2}/\d{1,2}/\d{4}"),
                         "nrc_notification_time_raw": field(body, "Notification Time", r"\d{1,2}:\d{2}\s*\[[A-Z]{2,4}\]"),
                         "nrc_event_date_raw": field(body, "Event Date", r"\d{1,2}/\d{1,2}/\d{4}"),
                         "nrc_event_time_raw": field(body, "Event Time", r"\d{1,2}:\d{2}\s*\[[A-Z]{2,4}\]"),
                         "nrc_last_update_date_raw": field(body, "Last Update Date", r"\d{1,2}/\d{1,2}/\d{4}"),
                         "notification_utc": notification.isoformat(),
                         "notification_minus_onset_minutes": int((notification - onset).total_seconds() / 60),
                         "source_evidence": f"Pinned NRC event notification report EN {number}; Notification Date/Time fields",
                         "notice_snapshot_sha256": source["sha256"],
                         "notice_retrieved_at_utc": source["retrieved_at"],
                         "public_posted_utc": "", "earliest_other_public_utc": "",
                         "confounder_flag": "not_assessed",
                         "notes": notes})
    if len(rows) != len(events):
        raise ValueError(f"Audited {len(rows)} notices but expected {len(events)}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, columns)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda row: (row["event_date"], row["event_id"])))
    print(f"Wrote {len(rows)} notice audits to {OUT}")


if __name__ == "__main__":
    main()
