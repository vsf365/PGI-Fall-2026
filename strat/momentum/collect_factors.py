"""Pin Kenneth French monthly market, size, value, and momentum factors."""

from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

import pandas as pd
import requests


ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/momentum-factors"
MANIFEST = ROOT / "data/manifests/momentum_factors.json"
BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FILES = {"ff3": "F-F_Research_Data_Factors_CSV.zip", "mom": "F-F_Momentum_Factor_CSV.zip"}


def monthly_block(raw_zip: bytes) -> pd.DataFrame:
    with ZipFile(io.BytesIO(raw_zip)) as archive:
        text = archive.read(archive.namelist()[0]).decode("latin1")
    rows = []
    for line in text.splitlines():
        if re.match(r"^\s*\d{6}\s*,", line):
            fields = [part.strip() for part in line.split(",")]
            rows.append(fields)
        elif rows:
            break
    if not rows:
        raise ValueError("No monthly factor block")
    return pd.DataFrame(rows)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    source = {}
    tables = {}
    for key, filename in FILES.items():
        response = requests.get(BASE + filename, timeout=30)
        response.raise_for_status()
        digest = hashlib.sha256(response.content).hexdigest()
        snapshot = RAW / f"{digest}.zip"
        if not snapshot.exists():
            snapshot.write_bytes(response.content)
        source[key] = {"url": BASE + filename, "sha256": digest,
                       "snapshot_path": snapshot.relative_to(ROOT).as_posix()}
        tables[key] = monthly_block(response.content)
    ff = tables["ff3"]
    mom = tables["mom"]
    if ff.shape[1] != 5 or mom.shape[1] != 2:
        raise ValueError("Unexpected factor columns")
    ff.columns = ["month", "mkt_rf", "smb", "hml", "rf"]
    mom.columns = ["month", "mom"]
    factors = ff.merge(mom, on="month", validate="one_to_one")
    factors = factors.loc[factors.month.str.match(r"^20(?:1[89]|2[0-6])\d{2}$")].copy()
    factors["month"] = factors.month.str.slice(0, 4) + "-" + factors.month.str.slice(4, 6)
    for column in ("mkt_rf", "smb", "hml", "rf", "mom"):
        factors[column] = pd.to_numeric(factors[column], errors="raise") / 100
    factors = factors.loc[factors.month.between("2018-01", "2026-11")].sort_values("month")
    if factors.month.duplicated().any():
        raise ValueError("Duplicate monthly factor")
    out = ROOT / "data/curated/momentum/factors_monthly.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(factors.to_csv(index=False).encode("utf-8"))
    manifest = {"source": "Kenneth R. French Data Library monthly CSV ZIP files",
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "files": source, "curated_path": out.relative_to(ROOT).as_posix(),
                "curated_sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
                "first_month": factors.month.iloc[0], "last_month": factors.month.iloc[-1]}
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"saved {len(factors)} factor months through {factors.month.iloc[-1]}")


if __name__ == "__main__":
    main()
