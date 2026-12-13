"""Collect MISO trips and hub prices for the out-of-sample MISO check.

Steps (each cached under data/raw/miso/, which git ignores):
  1. MISO-region scrams since 2023 from the NRC scram workbook.
  2. The official NRC event notice for each, parsed for onset time, NRC
     notification time, initial power and scram type.
  3. MISO hourly day-ahead (ex post) and real-time (final) LMPs at the eight
     MISO trading hubs, only for the days the estimator needs.
Writes data/curated/miso/trips.csv and data/curated/miso/hubs_hourly.csv.

    python research/miso_collect.py
"""
import csv
import io
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/miso"
OUT = ROOT / "data/curated/miso"
WORKBOOK = "https://www.nrc.gov/cdn/legacy/reactors/operating/dataset/scram-event-notifications.xlsx"
START = "2023-01-01"  # MISO daily price files are available from this date
HUBS = ["ARKANSAS.HUB", "ILLINOIS.HUB", "INDIANA.HUB", "LOUISIANA.HUB", "MICHIGAN.HUB",
        "MINN.HUB", "MS.HUB", "TEXAS.HUB"]
PLANT_HUB = {"Clinton": "ILLINOIS.HUB", "Callaway": "ILLINOIS.HUB", "Prairie Island": "MINN.HUB",
             "Monticello": "MINN.HUB", "Waterford": "LOUISIANA.HUB", "River Bend": "LOUISIANA.HUB",
             "Grand Gulf": "MS.HUB", "Arkansas Nuclear": "ARKANSAS.HUB", "Fermi": "MICHIGAN.HUB"}
TZ = {"EST": -5, "EDT": -4, "CST": -6, "CDT": -5}
MIN_POWER = 90  # the PJM study's threshold for the initial power level
session = requests.Session()


def miso_dockets():
    """Dockets the repo's PJM ledgers map to MISO, plus two Minnesota plants it never needed."""
    found = set()
    for period in ("development", "validation"):
        ledger = pd.read_csv(ROOT / f"data/curated/pilot/{period}-backfill-final/events.csv", dtype={"docket": str})
        for row in ledger.itertuples():
            if re.search(r"lists the generator in MISO\b", str(row.reason)):
                found.add(row.docket)
    return found | {"05000282", "05000306", "05000263"}  # Prairie Island 1/2, Monticello


def candidates():
    path = RAW / "scram.xlsx"
    if not path.exists():
        path.write_bytes(session.get(WORKBOOK, timeout=120).content)
    book = pd.read_excel(path, sheet_name="Public Site Data", dtype={"Docket": str})
    book["Date"] = pd.to_datetime(book.Date)
    return book[(book.Date >= START) & book.Docket.isin(miso_dockets()) & (book.NRC_retract_flag == 0)].reset_index(drop=True)


def notice_block(number, link):
    cache = RAW / "notices" / f"{number}.txt"
    if cache.exists():
        return cache.read_text()
    base = pd.Timestamp(re.search(r"/(\d{8})en", link).group(1))
    for offset in (0, 1, -1, 2, -2, 3, -3, 4, 5, 6):
        day = base + timedelta(days=offset)
        resp = session.get(f"https://www.nrc.gov/reading-rm/doc-collections/event-status/event/{day.year}/{day:%Y%m%d}en.html", timeout=60)
        if resp.status_code != 200:
            continue
        text = BeautifulSoup(resp.text, "html.parser").get_text("\n")
        text = re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", text))
        hit = re.search(rf"Event Number: ?{number}\b", text)
        if hit:
            nxt = re.search(r"Event Number: ?\d+", text[hit.start() + 20:])
            block = text[hit.start(): hit.start() + 20 + (nxt.start() if nxt else 6000)]
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(block)
            return block
    raise ValueError(f"notice {number} not found")


def field(text, name):
    hit = re.search(rf"{name}:\s*\n?\s*([^\n]+)", text)
    return hit.group(1).strip() if hit else None


def utc(date, clock):
    hour, minute, zone = re.match(r"(\d\d):(\d\d) \[(\w+)\]", clock).groups()
    if zone == "ET":
        zone = "EDT" if pd.to_datetime(date, format="%m/%d/%Y").month in range(4, 11) else "EST"
    stamp = pd.to_datetime(date, format="%m/%d/%Y") + pd.Timedelta(hours=int(hour), minutes=int(minute))
    return (stamp - pd.Timedelta(hours=TZ[zone])).tz_localize("UTC")


def parse(number, row):
    text = notice_block(number, row.Link)
    values = re.search(r"Current RX Mode\s*\n(.*?)Event Text", text, re.S).group(1).split("\n")
    values = [v.strip() for v in values if v.strip()]
    onset = utc(field(text, "Event Date"), field(text, "Event Time"))
    notified = utc(field(text, "Notification Date"), field(text, "Notification Time"))
    facility = field(text, "Facility")
    power = float(values[3])
    return {"event_id": f"MISO:{number}", "notification_number": number, "facility": facility,
            "unit": re.search(r"\[(\d)\]", text)[1], "onset_utc": onset, "notified_utc": notified,
            "notice_lag_hours": round((notified - onset).total_seconds() / 3600, 2),
            "scram_type": values[1], "initial_power_pct": power, "hub": PLANT_HUB[facility],
            "eligible": power >= MIN_POWER,
            "exclusion": "" if power >= MIN_POWER else "initial_power_below_threshold",
            "notice_url": row.Link, "event_date": (onset - pd.Timedelta(hours=5)).date().isoformat()}


def fetch_day(day):
    cache = RAW / "days" / f"{day:%Y%m%d}.csv"
    if cache.exists():
        return
    rows = []
    for kind, label in (("da_expost_lmp", "da"), ("rt_lmp_final", "rt")):
        for attempt in range(3):
            resp = session.get(f"https://docs.misoenergy.org/marketreports/{day:%Y%m%d}_{kind}.csv", timeout=90)
            if resp.status_code in (200, 404):
                break
            time.sleep(2)
        if resp.status_code != 200:
            raise ValueError(f"missing MISO {kind} for {day}")
        for line in csv.reader(io.StringIO(resp.text)):
            if len(line) >= 27 and line[0] in HUBS and line[2] == "LMP":
                rows += [(str(day), line[0], he + 1, label, line[3 + he]) for he in range(24)]
    cache.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=["date", "node", "he", "kind", "value"]).to_csv(cache, index=False)


def needed_days(trips):
    """MISO report days (Eastern Standard) covering each trip window and its 4+4 comparison weeks."""
    days = set()
    for onset in trips.onset_utc:
        for week in range(-4, 5):
            for hour in range(-8, 24):  # six hours before; six after plus a delay up to 12 hours
                stamp = (onset + pd.Timedelta(weeks=week, hours=hour)).floor("h")
                days.add((stamp - pd.Timedelta(hours=5)).date())
    return sorted(days)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cand = candidates()
    trips = pd.DataFrame([parse(str(r.Event_Notification_Number), r) for r in cand.itertuples()])
    trips.to_csv(OUT / "trips.csv", index=False)
    days = needed_days(trips[trips.eligible])
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(fetch_day, days))
    frames = [pd.read_csv(RAW / "days" / f"{d:%Y%m%d}.csv") for d in days]
    long = pd.concat(frames)
    long["value"] = pd.to_numeric(long.value)
    long["interval_start_utc"] = (pd.to_datetime(long.date) + pd.to_timedelta(long.he - 1, unit="h")
                                  + pd.Timedelta(hours=5)).dt.tz_localize("UTC")
    wide = long.pivot_table(index=["interval_start_utc", "node"], columns="kind", values="value").reset_index()
    wide.to_csv(OUT / "hubs_hourly.csv", index=False)
    print(len(trips), "MISO trips,", int(trips.eligible.sum()), "eligible;", len(days), "price days;", len(wide), "hub-hours")


if __name__ == "__main__":
    main()
