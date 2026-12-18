"""Pin and triage NRC reports for every national scram candidate.

Run from the repository root: python -m research.national_reactors.review_scram_notices
The report date in the legacy candidate URL is not trusted: an event number must
actually occur in the retrieved NRC report before its contents are used.
"""

import csv
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data/curated/national-reactors/national_scram_candidates.csv"
PILOT = ROOT / "data/curated/pilot"
RAW = ROOT / "data/raw/nrc/national-notices"
OUT = ROOT / "data/curated/national-reactors/national_scram_notice_review.csv"
SUMMARY = OUT.with_name("national_scram_notice_review_summary.json")
BASE = "https://www.nrc.gov/documents-reports/document-collections/events-reports-associated-with/event-notification-reports"
ZONES = {"ET": "America/New_York", "EST": "America/New_York", "EDT": "America/New_York",
         "CT": "America/Chicago", "CST": "America/Chicago", "CDT": "America/Chicago",
         "MT": "America/Denver", "MST": "America/Denver", "MDT": "America/Denver",
         "PT": "America/Los_Angeles", "PST": "America/Los_Angeles", "PDT": "America/Los_Angeles"}


def report_url(day):
    return f"{BASE}/{day.year}/{day:%Y%m%d}en"


def page_text(raw):
    return " ".join(BeautifulSoup(raw, "html.parser").get_text(" ", strip=True).split())


def blocks(raw):
    parts = re.split(r"\b(?:Power Reactor|Agreement State|Part 21) Event Number\s*:\s*(\d+)\b",
                     page_text(raw), flags=re.I)
    return dict(zip(parts[1::2], parts[2::2]))


def fetch(day):
    path = RAW / f"{day:%Y%m%d}.html"
    if path.exists():
        raw = path.read_bytes()
        return day, raw, "cached", ""
    url = report_url(day)
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        raw = response.content
        if "Event Notification Report" not in page_text(raw):
            raise ValueError("response lacks NRC report heading")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return day, raw, datetime.now(timezone.utc).isoformat(), ""
    except Exception as exc:
        return day, None, "", f"{type(exc).__name__}: {exc}"


def timestamp(body, prefix):
    d = re.search(rf"\b{prefix} Date\s*:\s*(\d{{1,2}}/\d{{1,2}}/\d{{4}})", body, re.I)
    t = re.search(rf"\b{prefix} Time\s*:\s*(\d{{1,2}}:\d{{2}})\s*\[([A-Z]{{2,4}})\]", body, re.I)
    if not d or not t or t[2].upper() not in ZONES:
        return "", ""
    raw = f"{d[1]} {t[1]} [{t[2]}]"
    try:
        local = datetime.strptime(f"{d[1]} {t[1]}", "%m/%d/%Y %H:%M").replace(tzinfo=ZoneInfo(ZONES[t[2].upper()]))
        return raw, local.astimezone(timezone.utc).isoformat()
    except ValueError:
        return raw, ""


def initial_powers(body):
    section = re.search(r"Power Reactor Unit Info\s+Unit SCRAM Code RX Crit Initial PWR Initial RX Mode Current PWR Current RX Mode\s+(.*?)\s+Event Text",
                        body, re.I)
    if not section:
        return []
    return [(int(unit), int(power)) for unit, power in
            re.findall(r"\b(\d+)\s+[A-Z]/[A-Z]\s+[YN]\s+(\d{1,3})\s+(?:Power Operation|Startup|Hot Shutdown|Cold Shutdown)", section[1], re.I)]


def reviewed_lookup():
    result = {}
    for folder in ("development-backfill-final", "validation-backfill-final"):
        with (PILOT / folder / "events.csv").open(newline="", encoding="utf-8") as handle:
            result.update({row["event_id"]: row for row in csv.DictReader(handle)})
    return result


def main():
    with INPUT.open(newline="", encoding="utf-8") as handle:
        candidates = list(csv.DictReader(handle))
    reviewed = reviewed_lookup()
    days = {date.fromisoformat(row["event_date"]) for row in candidates}
    pages = {}
    errors = {}
    retrievals = {}

    def collect(wanted):
        with ThreadPoolExecutor(max_workers=8) as pool:
            for future in as_completed([pool.submit(fetch, day) for day in wanted if day not in pages and day not in errors]):
                day, raw, retrieved, error = future.result()
                if raw is None:
                    errors[day] = error
                else:
                    pages[day] = (raw, blocks(raw))
                    retrievals[day] = retrieved

    collect(days)
    missing = [row for row in candidates if row["notification_number"] not in pages.get(date.fromisoformat(row["event_date"]), (None, {}))[1]]
    for delta in (1, -1, 2, -2):
        if not missing:
            break
        collect({date.fromisoformat(row["event_date"]) + timedelta(days=delta) for row in missing})
        missing = [row for row in missing if not any(row["notification_number"] in blocks_by_number
                   for _, blocks_by_number in pages.values())]

    rows = []
    for candidate in candidates:
        old = reviewed[candidate["event_id"]]
        number = candidate["notification_number"]
        event_day = date.fromisoformat(candidate["event_date"])
        match = next(((day, raw, page_blocks[number]) for day, (raw, page_blocks) in pages.items()
                      if number in page_blocks and abs((day - event_day).days) <= 2), None)
        raw_date, body, raw = "", "", None
        if match:
            day, raw, body = match
            raw_date = day.isoformat()
        heading = BeautifulSoup(raw, "html.parser").find("h1") if raw else None
        title = heading.get_text(" ", strip=True) if heading else ""
        title_date_match = re.search(r"Event Notification Report for ([A-Za-z]+ \d{1,2}, \d{4})", title, re.I)
        title_date = (datetime.strptime(title_date_match[1], "%B %d, %Y").date().isoformat()
                      if title_date_match else "")
        powers = initial_powers(body)
        unit_match = re.search(r"\bUnit\s+(\d+)\b", candidate["reactor"], re.I)
        unit = int(unit_match[1]) if unit_match else None
        matching_power = [power for u, power in powers if u == unit] if unit else [power for _, power in powers]
        initial = matching_power[0] if len(matching_power) == 1 else None
        notification_raw, notification_utc = timestamp(body, "Notification")
        event_raw, header_event_utc = timestamp(body, "Event")
        narrative = body.split("Event Text", 1)[-1] if body else ""
        planned_cue = bool(re.search(r"\b(?:planned|scheduled)\s+(?:shutdown|outage|trip|scram)\b", narrative, re.I))
        is_retracted = old["retracted"].lower() == "true"
        existing = old["classification"]
        if is_retracted:
            status = "retracted"
        elif existing == "not_a_trip":
            status = "not_a_trip_reviewed"
        elif existing == "planned":
            status = "planned_reviewed"
        elif existing == "ambiguous":
            status = "ambiguous_reviewed"
        elif existing == "unplanned" and old["eligible"].lower() == "true":
            status = "confirmed_unplanned_near_full_pjm"
        elif existing == "unplanned":
            status = "unplanned_reviewed_other_exclusion"
        elif not body:
            status = "notice_not_found"
        elif planned_cue:
            status = "planned_cue_requires_review"
        elif initial is not None and initial >= 90:
            status = "near_full_scram_requires_review"
        elif initial is not None:
            status = "below_90_initial_power_requires_review"
        else:
            status = "power_or_unit_ambiguous_requires_review"
        rows.append({
            "event_id": candidate["event_id"], "event_date": candidate["event_date"],
            "docket": candidate["docket"], "reactor": candidate["reactor"], "scope": candidate["scope"],
            "notification_number": number, "legacy_notice_url": candidate["notice_url"],
            "matched_report_date": raw_date, "report_title_date": title_date,
            "matched_report_url": report_url(date.fromisoformat(raw_date)) + "#en" + number if raw_date else "",
            "snapshot_path": str((RAW / f"{date.fromisoformat(raw_date):%Y%m%d}.html").relative_to(ROOT)) if raw_date else "",
            "snapshot_sha256": hashlib.sha256(raw).hexdigest() if raw else "",
            "snapshot_retrieved_utc": retrievals.get(date.fromisoformat(raw_date), "") if raw_date else "",
            "notice_event_time_raw": event_raw, "notice_event_header_utc": header_event_utc,
            "reviewed_physical_onset_utc": old["onset_utc"],
            "notification_time_raw": notification_raw, "nrc_received_utc": notification_utc,
            "public_posted_utc": "", "initial_power_pct_notice": initial if initial is not None else "",
            "unit_power_pairs": ";".join(f"{u}:{p}" for u, p in powers),
            "planned_language_cue": planned_cue, "existing_classification": existing,
            "review_status": status, "existing_eligible": old["eligible"],
            "known_in_advance_reviewed": old["known_in_advance"], "existing_review_reason": old["reason"],
            "notice_excerpt": narrative[:500],
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    counts = {status: sum(row["review_status"] == status for row in rows) for status in sorted({r["review_status"] for r in rows})}
    summary = {"candidate_count": len(rows), "matched_notices": sum(bool(r["matched_report_date"]) for r in rows),
               "legacy_report_date_wrong": sum(bool(r["matched_report_date"]) and re.search(r"/(\d{8})en", r["legacy_notice_url"]).group(1) != r["matched_report_date"].replace("-", "") for r in rows),
               "status_counts": counts, "fetch_errors": {day.isoformat(): error for day, error in errors.items()},
               "method": "NRC event number matched to saved report HTML; outside-PJM classifications are conservative triage, not manual confirmations. Public posting timestamp is unavailable."}
    SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
