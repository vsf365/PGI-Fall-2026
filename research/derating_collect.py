"""Download EIA-930 hourly nuclear generation for PJM and MISO.

EIA publishes six-month balance files with net generation by fuel for every
balancing authority. Each file is large, so only PJM and MISO nuclear rows are
kept. Writes data/curated/derating/nuclear_hourly.csv.

    python research/derating_collect.py
"""
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/eia930"
OUT = ROOT / "data/curated/derating"
URL = "https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_BALANCE_{y}_{h}.csv"
HALVES = {"Jan_Jun": "H1", "Jul_Dec": "H2"}
COLS = ["Balancing Authority", "UTC Time at End of Hour", "Net Generation (MW) from Nuclear",
        "Net Generation (MW) from Nuclear (Adjusted)"]


def one(year, half):
    cache = RAW / f"{year}_{half}.csv"
    if cache.exists():
        return pd.read_csv(cache)
    resp = requests.get(URL.format(y=year, h=half), timeout=600)
    if resp.status_code != 200:
        return None
    frame = pd.read_csv(pd.io.common.BytesIO(resp.content), usecols=lambda c: c in COLS, low_memory=False)
    if "Net Generation (MW) from Nuclear" not in frame:  # files before mid-2018 have no fuel breakdown
        return None
    if "Net Generation (MW) from Nuclear (Adjusted)" not in frame:
        frame["Net Generation (MW) from Nuclear (Adjusted)"] = frame["Net Generation (MW) from Nuclear"]
    frame = frame[frame["Balancing Authority"].isin(["PJM", "MISO"])]
    RAW.mkdir(parents=True, exist_ok=True)
    frame.to_csv(cache, index=False)
    return frame


def main():
    frames = []
    for year in range(2018, 2027):
        for half in HALVES:
            f = one(year, half)
            print(year, half, "missing" if f is None else len(f))
            if f is not None:
                frames.append(f)
    d = pd.concat(frames)
    end = pd.to_datetime(d["UTC Time at End of Hour"], format="%m/%d/%Y %I:%M:%S %p", utc=True)
    out = pd.DataFrame({"ba": d["Balancing Authority"], "interval_start_utc": end - pd.Timedelta(hours=1),
                        "nuclear_mw_raw": pd.to_numeric(d["Net Generation (MW) from Nuclear"], errors="coerce"),
                        "nuclear_mw": pd.to_numeric(d["Net Generation (MW) from Nuclear (Adjusted)"], errors="coerce")})
    out = out.drop_duplicates(["ba", "interval_start_utc"]).sort_values(["ba", "interval_start_utc"])
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT / "nuclear_hourly.csv", index=False)
    print(out.groupby("ba").agg(rows=("nuclear_mw", "size"), missing=("nuclear_mw", lambda s: s.isna().sum()),
                                start=("interval_start_utc", "min"), end=("interval_start_utc", "max")))


if __name__ == "__main__":
    main()
