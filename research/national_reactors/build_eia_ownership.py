"""Pin EIA's reactor ownership page and link its units to NRC status names.

The page was released in 2025 and includes operable units only. Its owners
must not be treated as historical owners for the 2018-2023 event study.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from bs4 import BeautifulSoup
import pandas as pd
import requests


ROOT = Path(__file__).resolve().parents[2]
URL = "https://www.eia.gov/nuclear/reactors/ownership.php"
RELEASE_DATE = "2025-08-20"
RAW = ROOT / "data/raw/eia/reactor_ownership"
MANIFEST = ROOT / "data/manifests/eia_reactor_ownership.json"
OUTPUT = ROOT / "data/curated/national-reactors"

# Audited EIA plant-name -> NRC status-name base. Generator numbers are added
# below except for the listed NRC names that have no number suffix.
PLANT_BASES = {
    "Arkansas Nuclear One": "Arkansas Nuclear",
    "Beaver Valley": "Beaver Valley",
    "Braidwood Generation Station": "Braidwood",
    "Browns Ferry": "Browns Ferry",
    "Brunswick Nuclear": "Brunswick",
    "Byron Generating Station": "Byron",
    "Callaway": "Callaway",
    "Calvert Cliffs Nuclear Power Plant": "Calvert Cliffs",
    "Catawba": "Catawba",
    "Clinton Power Station": "Clinton",
    "Columbia Generating Station": "Columbia Generating Station",
    "Comanche Peak": "Comanche Peak",
    "Cooper Nuclear Station": "Cooper",
    "Davis Besse": "Davis-Besse",
    "Diablo Canyon": "Diablo Canyon",
    "Donald C Cook": "D.C. Cook",
    "Dresden Generating Station": "Dresden",
    "Edwin I Hatch": "Hatch",
    "Fermi": "Fermi",
    "Grand Gulf": "Grand Gulf",
    "H B Robinson": "Robinson",
    "Harris": "Harris",
    "James A Fitzpatrick": "FitzPatrick",
    "Joseph M Farley": "Farley",
    "LaSalle Generating Station": "LaSalle",
    "Limerick": "Limerick",
    "McGuire": "McGuire",
    "Millstone": "Millstone",
    "Monticello Nuclear Facility": "Monticello",
    "Nine Mile Point Nuclear Station": "Nine Mile Point",
    "North Anna": "North Anna",
    "Oconee": "Oconee",
    "PSEG Hope Creek Generating Station": "Hope Creek",
    "PSEG Salem Generating Station": "Salem",
    "Palo Verde": "Palo Verde",
    "Peach Bottom": "Peach Bottom",
    "Perry": "Perry",
    "Point Beach Nuclear Plant": "Point Beach",
    "Prairie Island": "Prairie Island",
    "Quad Cities Generating Station": "Quad Cities",
    "R E Ginna Nuclear Power Plant": "Ginna",
    "River Bend": "River Bend Station",
    "Seabrook": "Seabrook",
    "Sequoyah": "Sequoyah",
    "South Texas Project": "South Texas",
    "St Lucie": "Saint Lucie",
    "Surry": "Surry",
    "TalenEnergy Susquehanna": "Susquehanna",
    "Turkey Point": "Turkey Point",
    "V C Summer": "Summer",
    "Vogtle": "Vogtle",
    "Waterford 3": "Waterford 3",
    "Watts Bar Nuclear Plant": "Watts Bar",
    "Wolf Creek Generating Station": "Wolf Creek",
}
NO_SUFFIX = {
    "Callaway", "Clinton Power Station", "Columbia Generating Station",
    "Cooper Nuclear Station", "Davis Besse", "James A Fitzpatrick",
    "Monticello Nuclear Facility", "R E Ginna Nuclear Power Plant",
    "V C Summer", "Waterford 3",
}
HISTORIC_UNITS_ABSENT_FROM_EIA_PAGE = {
    "Duane Arnold", "Indian Point 2", "Indian Point 3", "Oyster Creek",
    "Palisades", "Pilgrim 1", "Three Mile Island 1",
}
EXTRA_STATUS_ALIAS = {"River Bend 1": "River Bend Station 1"}

# The 20 dockets already mapped to dated equity exposures. This is only a
# join to the existing map; EIA's 2025 owner names do not rewrite it.
EXISTING_DOCKET_STATUS = {
    "Dresden 2": "05000237", "Dresden 3": "05000249",
    "Quad Cities 1": "05000254", "Quad Cities 2": "05000265",
    "Peach Bottom 2": "05000277", "Peach Bottom 3": "05000278",
    "Salem 2": "05000311", "D.C. Cook 1": "05000315",
    "D.C. Cook 2": "05000316", "Calvert Cliffs 2": "05000318",
    "Beaver Valley 1": "05000334", "North Anna 1": "05000338",
    "Davis-Besse": "05000346", "Limerick 1": "05000352",
    "LaSalle 2": "05000374", "Susquehanna 1": "05000387",
    "Susquehanna 2": "05000388", "Beaver Valley 2": "05000412",
    "Perry 1": "05000440", "Braidwood 1": "05000456",
}

# NRC docket -> NRC daily-status name, checked against the reactor names in
# the existing 2018-2023 scram ledger. River Bend uses its later status alias.
SCRAM_DOCKET_STATUS = dict(line.split(" ", 1) for line in """
05000220 Nine Mile Point 1
05000237 Dresden 2
05000244 Ginna
05000247 Indian Point 2
05000249 Dresden 3
05000250 Turkey Point 3
05000251 Turkey Point 4
05000254 Quad Cities 1
05000255 Palisades
05000259 Browns Ferry 1
05000260 Browns Ferry 2
05000261 Robinson 2
05000263 Monticello
05000265 Quad Cities 2
05000266 Point Beach 1
05000269 Oconee 1
05000270 Oconee 2
05000272 Salem 1
05000275 Diablo Canyon 1
05000277 Peach Bottom 2
05000278 Peach Bottom 3
05000282 Prairie Island 1
05000286 Indian Point 3
05000287 Oconee 3
05000293 Pilgrim 1
05000296 Browns Ferry 3
05000298 Cooper
05000306 Prairie Island 2
05000311 Salem 2
05000313 Arkansas Nuclear 1
05000315 D.C. Cook 1
05000316 D.C. Cook 2
05000318 Calvert Cliffs 2
05000321 Hatch 1
05000323 Diablo Canyon 2
05000324 Brunswick 2
05000325 Brunswick 1
05000327 Sequoyah 1
05000328 Sequoyah 2
05000331 Duane Arnold
05000333 FitzPatrick
05000334 Beaver Valley 1
05000335 Saint Lucie 1
05000336 Millstone 2
05000338 North Anna 1
05000339 North Anna 2
05000341 Fermi 2
05000346 Davis-Besse
05000348 Farley 1
05000352 Limerick 1
05000353 Limerick 2
05000354 Hope Creek 1
05000364 Farley 2
05000366 Hatch 2
05000368 Arkansas Nuclear 2
05000369 McGuire 1
05000370 McGuire 2
05000374 LaSalle 2
05000382 Waterford 3
05000387 Susquehanna 1
05000388 Susquehanna 2
05000389 Saint Lucie 2
05000390 Watts Bar 1
05000391 Watts Bar 2
05000395 Summer
05000397 Columbia Generating Station
05000400 Harris 1
05000410 Nine Mile Point 2
05000412 Beaver Valley 2
05000413 Catawba 1
05000414 Catawba 2
05000416 Grand Gulf 1
05000423 Millstone 3
05000424 Vogtle 1
05000425 Vogtle 2
05000440 Perry 1
05000443 Seabrook 1
05000445 Comanche Peak 1
05000446 Comanche Peak 2
05000456 Braidwood 1
05000458 River Bend Station 1
05000461 Clinton
05000482 Wolf Creek 1
05000483 Callaway
05000498 South Texas 1
05000528 Palo Verde 1
05000529 Palo Verde 2
05000530 Palo Verde 3
05200025 Vogtle 3
""".strip().splitlines())


def pin_page() -> dict:
    response = requests.get(URL, timeout=60)
    response.raise_for_status()
    content = response.content
    digest = hashlib.sha256(content).hexdigest()
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / f"eia_reactor_ownership_{RELEASE_DATE}_{digest[:12]}.html"
    if not path.exists():
        path.write_bytes(content)
    manifest = {
        "source_url": URL,
        "source_release_date": RELEASE_DATE,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "raw_path": path.relative_to(ROOT).as_posix(),
        "sha256": digest,
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def parse_page(content: bytes) -> pd.DataFrame:
    soup = BeautifulSoup(content, "html.parser")
    page_text = soup.get_text(" ", strip=True)
    if "Data Released: August 20, 2025" not in page_text:
        raise ValueError("EIA ownership release date changed; review the source")
    tables = soup.find_all("table")
    if len(tables) != 1:
        raise ValueError(f"Expected one EIA ownership table, got {len(tables)}")
    cells = [
        [" ".join(cell.get_text(" ", strip=True).split()) for cell in tr.find_all(["th", "td"])]
        for tr in tables[0].find_all("tr")
    ]
    if len(cells[0]) != 5 or "Generator ID" not in cells[0][1]:
        raise ValueError("Unexpected EIA ownership table header")
    rows = [row for row in cells[1:] if len(row) == 5]
    if len(rows) != 157:
        raise ValueError(f"Expected 157 owner rows in pinned EIA release, got {len(rows)}")
    frame = pd.DataFrame(rows, columns=[
        "eia_plant_name", "eia_generator_id", "operator_name", "owner_name", "ownership_pct",
    ])
    frame["ownership_pct"] = pd.to_numeric(
        frame.ownership_pct.str.removesuffix("%"), errors="raise"
    )
    if frame[["eia_plant_name", "eia_generator_id", "owner_name"]].duplicated().any():
        raise ValueError("Duplicate EIA unit-owner row")
    shares = frame.groupby(["eia_plant_name", "eia_generator_id"]).ownership_pct.sum()
    if not shares.between(99.95, 100.05).all():
        raise ValueError(f"EIA owner shares do not sum to 100: {shares[~shares.between(99.95, 100.05)]}")
    return frame


def build(manifest: dict) -> dict:
    raw_path = ROOT / manifest["raw_path"]
    content = raw_path.read_bytes()
    if hashlib.sha256(content).hexdigest() != manifest["sha256"]:
        raise ValueError("Pinned EIA HTML hash mismatch")
    owners = parse_page(content)
    plants = set(owners.eia_plant_name)
    if plants != set(PLANT_BASES):
        raise ValueError(f"EIA plant names changed: missing={set(PLANT_BASES)-plants}, new={plants-set(PLANT_BASES)}")

    unique_units = owners[["eia_plant_name", "eia_generator_id"]].drop_duplicates().copy()
    unique_units["nrc_status_unit_name"] = unique_units.apply(
        lambda row: PLANT_BASES[row.eia_plant_name]
        if row.eia_plant_name in NO_SUFFIX
        else f"{PLANT_BASES[row.eia_plant_name]} {row.eia_generator_id}",
        axis=1,
    )
    if unique_units.nrc_status_unit_name.duplicated().any():
        raise ValueError("Two EIA units resolve to the same NRC status name")
    alias = unique_units.loc[unique_units.nrc_status_unit_name.eq("River Bend Station 1")].copy()
    if len(alias) != 1:
        raise ValueError("River Bend alias cannot be resolved")
    alias["nrc_status_unit_name"] = "River Bend 1"
    unique_units = pd.concat([unique_units, alias], ignore_index=True)

    status = pd.read_csv(OUTPUT / "status_unit_inventory.csv")
    actual_names = set(status.unit_name)
    expected_names = set(unique_units.nrc_status_unit_name) | HISTORIC_UNITS_ABSENT_FROM_EIA_PAGE
    if actual_names != expected_names:
        raise ValueError(f"NRC/EIA unit coverage mismatch: missing={actual_names-expected_names}, extra={expected_names-actual_names}")
    crosswalk = status[["unit_name", "first_report_date", "last_report_date"]].rename(
        columns={"unit_name": "nrc_status_unit_name"}
    ).merge(unique_units, on="nrc_status_unit_name", how="left", validate="one_to_one")
    crosswalk["match_status"] = crosswalk.eia_plant_name.notna().map(
        {True: "matched_2025_operable_table", False: "absent_from_2025_operable_table"}
    )
    crosswalk["existing_equity_map_docket"] = crosswalk.nrc_status_unit_name.map(EXISTING_DOCKET_STATUS).fillna("")
    mapped_dockets = set(pd.read_csv(
        ROOT / "data/curated/equity-mapping/reactor_universe.csv", dtype={"reactor_id": str}
    ).reactor_id)
    if set(EXISTING_DOCKET_STATUS.values()) != mapped_dockets:
        raise ValueError("Existing equity map changed; review the docket/status join")
    if any(SCRAM_DOCKET_STATUS[docket] != name for name, docket in EXISTING_DOCKET_STATUS.items()):
        raise ValueError("Existing equity docket/status joins disagree with national scram joins")

    owners["source_release_date"] = RELEASE_DATE
    owners["source_url"] = URL
    links = crosswalk.merge(owners, on=["eia_plant_name", "eia_generator_id"], how="left", validate="many_to_many")
    if len(links) != 157 + 1 + len(HISTORIC_UNITS_ABSENT_FROM_EIA_PAGE):
        raise ValueError("Unexpected number of NRC-to-EIA ownership link rows")
    docket_inventory = pd.read_csv(OUTPUT / "scram_docket_inventory.csv", dtype={"docket": str})
    if set(docket_inventory.docket) != set(SCRAM_DOCKET_STATUS):
        raise ValueError("Scram docket inventory changed; review docket/status join")
    docket_inventory["nrc_status_unit_name"] = docket_inventory.docket.map(SCRAM_DOCKET_STATUS)
    docket_crosswalk = docket_inventory.merge(
        crosswalk[["nrc_status_unit_name", "eia_plant_name", "eia_generator_id", "match_status"]],
        on="nrc_status_unit_name", how="left", validate="one_to_one",
    )
    if docket_crosswalk.match_status.isna().any():
        raise ValueError("Scram docket without a matched NRC status name")
    docket_links = docket_crosswalk.merge(
        owners, on=["eia_plant_name", "eia_generator_id"], how="left", validate="many_to_many",
    )
    OUTPUT.mkdir(parents=True, exist_ok=True)
    owners.to_csv(OUTPUT / "eia_ownership_snapshot.csv", index=False)
    crosswalk.to_csv(OUTPUT / "nrc_eia_unit_crosswalk.csv", index=False)
    links.to_csv(OUTPUT / "nrc_eia_ownership_links.csv", index=False)
    docket_crosswalk.to_csv(OUTPUT / "scram_docket_eia_crosswalk.csv", index=False)
    docket_links.to_csv(OUTPUT / "scram_docket_eia_ownership_links.csv", index=False)
    summary = {
        "source_url": URL,
        "source_release_date": RELEASE_DATE,
        "source_retrieved_at": manifest["retrieved_at"],
        "raw_sha256": manifest["sha256"],
        "eia_owner_rows": len(owners),
        "eia_unique_units": len(owners[["eia_plant_name", "eia_generator_id"]].drop_duplicates()),
        "nrc_reported_names": len(crosswalk),
        "nrc_names_matched_to_eia": int(crosswalk.eia_plant_name.notna().sum()),
        "nrc_names_absent_from_eia": int(crosswalk.eia_plant_name.isna().sum()),
        "existing_equity_map_dockets_linked": int(crosswalk.existing_equity_map_docket.ne("").sum()),
        "scram_dockets_linked_to_eia": int(docket_crosswalk.eia_plant_name.notna().sum()),
        "scram_dockets_absent_from_eia": int(docket_crosswalk.eia_plant_name.isna().sum()),
    }
    (OUTPUT / "eia_ownership_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Fetch and pin the EIA page before building")
    args = parser.parse_args()
    if args.fetch:
        manifest = pin_page()
    else:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    print(json.dumps(build(manifest), indent=2))


if __name__ == "__main__":
    main()
