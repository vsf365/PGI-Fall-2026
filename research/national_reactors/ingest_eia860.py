"""Pin the EIA-860 annual archives used for historical nuclear ownership."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import zipfile
from io import BytesIO

import requests


ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/eia/eia860"
MANIFEST = ROOT / "data/manifests/eia860_national.json"
YEARS = range(2018, 2024)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    entries = {}
    for year in YEARS:
        url = f"https://www.eia.gov/electricity/data/eia860/archive/xls/eia860{year}.zip"
        response = requests.get(url, timeout=120)
        response.raise_for_status()
        content = response.content
        with zipfile.ZipFile(BytesIO(content)) as archive:
            names = archive.namelist()
            if not any(name.startswith("3_1_Generator") for name in names):
                raise ValueError(f"No generator workbook in EIA-860 {year}")
            if not any(name.startswith("4___Owner") for name in names):
                raise ValueError(f"No owner workbook in EIA-860 {year}")
        digest = hashlib.sha256(content).hexdigest()
        path = RAW / f"eia860{year}_{digest[:12]}.zip"
        if not path.exists():
            path.write_bytes(content)
        entries[str(year)] = {
            "source_url": url,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "raw_path": path.relative_to(ROOT).as_posix(),
            "sha256": digest,
            "bytes": len(content),
        }
        print(year, len(content), digest[:12], flush=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
