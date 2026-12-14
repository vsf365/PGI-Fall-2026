"""Audit NRC receipt times for the non-Constellation equity-mapping trips.

This intentionally does not equate NRC notification/receipt with public posting.
"""

import csv
import json
from pathlib import Path
import re

import pandas as pd
from bs4 import BeautifulSoup

from src.labels.pjm_events import notice_timestamps


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("notices_other.csv")
EVENTS = ROOT / "data/curated/equity-mapping/events_to_map.csv"
DOCKETS = {
    "05000311", "05000315", "05000316", "05000334", "05000412",
    "05000338", "05000346", "05000387", "05000388", "05000440",
}
FIELDS = (
    "event_id", "reactor_id", "onset_utc", "notice_url", "nrc_event_number",
    "notification_local", "notification_utc", "onset_to_notification_hours",
    "source_evidence", "source_url", "source_id", "report_date",
    "last_update_date", "revision_imported_date", "pinned_retrieved_at",
    "public_posted_utc", "earliest_other_public_utc",
    "other_public_source_url", "confounder_flag", "confounder_source_url", "notes",
)

CONFOUNDERS = {
    "2019:3": ("weather_causal;coincident_other_unit_reduction",
               "NRC notice attributes Salem 2 trip to frazil ice and says Salem 1 also reduced output to 88%.", ""),
    "2019:44": ("planned_testing_trigger",
                "NRC notice says the unplanned Davis-Besse trip occurred during planned main-turbine valve testing.", ""),
    "2021:18": ("planned_testing_trigger",
                "NRC notice attributes the Davis-Besse turbine trip to a breaker failure during functional testing.", ""),
    "2021:23": ("planned_coastdown_baseline",
                "NRC notice says Beaver Valley 2 was already at about 90% power for end-of-cycle coastdown.", ""),
    "2022:8": ("planned_testing_trigger",
               "NRC notice says North Anna 1 tripped during periodic control-rod operability testing.", ""),
    "2022:37": ("system_wide_winter_storm",
                "PJM says Winter Storm Elliott affected its region Dec. 23-25; a PJM-wide conservation call preceded the Salem 2 trip. This is calendar/system confounding, not proof the storm caused this reactor trip.",
                "https://www.pjm.com/markets-and-operations/winter-storm-elliott"),
    "2023:1": ("operational_switching_trigger",
               "NRC notice says Perry tripped while restoring power to digital feedwater control stations.", ""),
    "2023:24": ("operational_switching_trigger",
                "NRC notice says Perry tripped during a reactor-protection-system bus shift.", ""),
}


def text_block(raw: bytes, number: str) -> str:
    text = " ".join(BeautifulSoup(raw, "html.parser").get_text(" ", strip=True).split())
    blocks = re.split(r"\b(?:Power Reactor|Agreement State|Part 21) Event Number\s*:\s*(\d+)\b", text, flags=re.I)
    entries = dict(zip(blocks[1::2], blocks[2::2]))
    if number not in entries:
        raise ValueError(f"NRC event {number} missing from pinned source")
    return entries[number]


def source_map():
    result = {}
    for period in ("development", "validation"):
        base = ROOT / "data/raw/trip-response" / period
        manifest = json.loads((base / "inputs.json").read_text(encoding="utf-8"))
        for item in manifest["sources"]:
            if item["kind"] != "nrc_notice":
                continue
            event_id = item["metadata"].get("event_id", "")
            if event_id in result:
                raise ValueError(f"Duplicate pinned source for {event_id}")
            result[event_id] = (item, (base / item["path"]).read_bytes())
    return result


def main():
    sources = source_map()
    rows = []
    with EVENTS.open(newline="", encoding="utf-8") as stream:
        events = list(csv.DictReader(stream))
    for event in events:
        if event["reactor_id"] not in DOCKETS:
            continue
        event_id = event["event_id"]
        item, raw = sources[event_id]
        match = re.search(r"#en(\d+)$", event["notice_url"], flags=re.I)
        if not match:
            raise ValueError(f"No event number in {event_id} URL")
        number = match[1]
        times = notice_timestamps(raw)
        if number not in times:
            raise ValueError(f"No NRC notification timestamp for {event_id}")
        body = text_block(raw, number)
        date = re.search(r"\bNotification Date\s*:\s*(\d{1,2}/\d{1,2}/\d{4})", body, re.I)
        clock = re.search(r"\bNotification Time\s*:\s*(\d{1,2}:\d{2})\s*\[([A-Z]{2,4})\]", body, re.I)
        last = re.search(r"\bLast Update Date\s*:\s*(\d{1,2}/\d{1,2}/\d{4})", body, re.I)
        revision = re.search(r"\bEN Revision Imported Date\s*:\s*(\d{1,2}/\d{1,2}/\d{4})", body, re.I)
        if not date or not clock:
            raise ValueError(f"Raw notification fields missing for {event_id}")
        onset = pd.Timestamp(event["onset_utc"])
        notified = times[number]
        if onset.tzinfo is None:
            raise ValueError(f"Naive onset for {event_id}")
        page = re.search(r"/(\d{8})en(?:\.html)?$", item["source"], re.I)
        report_date = pd.to_datetime(page[1]).date().isoformat() if page else ""
        flag, context, context_url = CONFOUNDERS.get(event_id, ("", "", ""))
        notes = "NRC receipt time only; pinned manifest published_at is null. Report-page date and Last Update Date do not prove intraday public posting."
        if revision:
            notes += " Saved page contains later EN revision text; do not assume current narrative was in the initial notice."
        if context:
            notes += " " + context
        if report_date and report_date < pd.to_datetime(date[1]).date().isoformat():
            notes += " Report-page date precedes NRC notification date; it cannot be the first public availability date for this notice."
        rows.append({
            "event_id": event_id, "reactor_id": event["reactor_id"],
            "onset_utc": onset.isoformat(), "notice_url": event["notice_url"],
            "nrc_event_number": number,
            "notification_local": f"{date[1]} {clock[1]} [{clock[2]}]",
            "notification_utc": notified.isoformat(),
            "onset_to_notification_hours": round((notified - onset).total_seconds() / 3600, 3),
            "source_evidence": "Pinned NRC Event Notification Report, matched event number and Notification Date/Time fields",
            "source_url": item["source"], "source_id": item["id"],
            "report_date": report_date,
            "last_update_date": last[1] if last else "",
            "revision_imported_date": revision[1] if revision else "",
            "pinned_retrieved_at": item["retrieved_at"],
            "public_posted_utc": "", "earliest_other_public_utc": "",
            "other_public_source_url": "", "confounder_flag": flag,
            "confounder_source_url": context_url or (item["source"] if flag else ""),
            "notes": notes,
        })
    if len(rows) != 21:
        raise ValueError(f"Expected 21 eligible non-Constellation trips, found {len(rows)}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} NRC receipt audits to {OUT}")


if __name__ == "__main__":
    main()
