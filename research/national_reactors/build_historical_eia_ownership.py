"""Extract 2018-2023 nuclear owner shares from pinned annual EIA-860 files.

Annual survey ownership is a research baseline, not a dated legal transfer
record or evidence that the annual release was available during that year.
"""

from __future__ import annotations

from io import BytesIO
import hashlib
import json
from pathlib import Path
import zipfile

import pandas as pd

from research.national_reactors.build_eia_ownership import PLANT_BASES, NO_SUFFIX


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data/manifests/eia860_national.json"
OUTPUT = ROOT / "data/curated/national-reactors"
HISTORIC_BASES = {
    "Duane Arnold Energy Center": "Duane Arnold",
    "Indian Point 2": "Indian Point 2",
    "Indian Point 3": "Indian Point 3",
    "Oyster Creek": "Oyster Creek",
    "Palisades": "Palisades",
    "Pilgrim Nuclear Power Station": "Pilgrim",
    "Three Mile Island": "Three Mile Island",
}
HISTORIC_NO_SUFFIX = {"Duane Arnold Energy Center", "Indian Point 2", "Indian Point 3", "Oyster Creek", "Palisades"}
CENG_UNITS = {"Calvert Cliffs 1", "Calvert Cliffs 2", "Ginna", "Nine Mile Point 1", "Nine Mile Point 2"}
CENG_TRANSFER_SOURCE = "https://adamswebsearch2.nrc.gov/webSearch2/main.jsp?AccessionNumber=ML21277A248"
EXELON_SPIN_SOURCE = "https://www.sec.gov/Archives/edgar/data/1868275/000186827523000014/ceg-20221231.htm"
NO_SUFFIX_GENERATOR_ID = {
    "Callaway": "1", "Clinton Power Station": "1",
    "Columbia Generating Station": "2", "Cooper Nuclear Station": "1",
    "Davis Besse": "1", "James A Fitzpatrick": "1",
    "Monticello Nuclear Facility": "1", "R E Ginna Nuclear Power Plant": "1",
    "V C Summer": "1", "Waterford 3": "3",
    "Duane Arnold Energy Center": "1", "Indian Point 2": "2",
    "Indian Point 3": "3", "Oyster Creek": "1", "Palisades": "1",
}


def workbook(archive: zipfile.ZipFile, prefix: str) -> BytesIO:
    candidates = [name for name in archive.namelist() if name.startswith(prefix) and name.endswith(".xlsx")]
    if len(candidates) != 1:
        raise ValueError(f"Expected one {prefix} workbook, got {candidates}")
    return BytesIO(archive.read(candidates[0]))


def unit_name(plant: str, generator: str) -> str:
    bases = PLANT_BASES | HISTORIC_BASES
    if plant not in bases:
        raise KeyError(f"Unmapped EIA nuclear plant {plant!r}")
    if plant in NO_SUFFIX | HISTORIC_NO_SUFFIX:
        return bases[plant]
    return f"{bases[plant]} {generator}"


def rows_for_year(year: int, path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    with zipfile.ZipFile(path) as archive:
        generator_book = workbook(archive, "3_1_Generator")
        owner_book = workbook(archive, "4___Owner")
    operable = pd.read_excel(generator_book, sheet_name="Operable", header=1, dtype={"Generator ID": str})
    generator_book.seek(0)
    retired = pd.read_excel(generator_book, sheet_name="Retired and Canceled", header=1, dtype={"Generator ID": str})
    generators = pd.concat([operable, retired], ignore_index=True)
    generators.columns = generators.columns.astype(str).str.strip()
    generators = generators.loc[generators.Technology.astype(str).eq("Nuclear")].copy()
    generators["Plant Code"] = pd.to_numeric(generators["Plant Code"], errors="raise").astype(int)
    generators["Generator ID"] = generators["Generator ID"].astype(str).str.strip()
    generators["Plant Name"] = generators["Plant Name"].astype(str).str.split().str.join(" ")
    generators["Utility Name"] = generators["Utility Name"].astype(str).str.split().str.join(" ")
    generators = generators.loc[
        generators["Plant Name"].isin(set(PLANT_BASES) | set(HISTORIC_BASES))
    ].copy()
    generators = generators.loc[
        [plant not in NO_SUFFIX_GENERATOR_ID or generator == NO_SUFFIX_GENERATOR_ID[plant]
         for plant, generator in zip(generators["Plant Name"], generators["Generator ID"])]
    ].copy()
    generators["nrc_status_unit_name"] = [
        unit_name(plant, generator)
        for plant, generator in zip(generators["Plant Name"], generators["Generator ID"])
    ]
    status_names = set(pd.read_csv(OUTPUT / "status_unit_inventory.csv").unit_name)
    generators = generators.loc[
        generators.nrc_status_unit_name.isin(status_names)
        | generators.nrc_status_unit_name.eq("River Bend Station 1")
    ].copy()
    if generators.duplicated(["Plant Code", "Generator ID"]).any():
        raise ValueError(f"Duplicate EIA nuclear plant/generator in {year}")
    if generators.nrc_status_unit_name.duplicated().any():
        raise ValueError(f"Duplicate NRC status unit assignment in EIA-860 {year}")

    owners = pd.read_excel(owner_book, sheet_name="Ownership", header=1, dtype={"Generator ID": str})
    owners.columns = owners.columns.astype(str).str.strip()
    owners["Plant Code"] = pd.to_numeric(owners["Plant Code"], errors="coerce")
    owners = owners.dropna(subset=["Plant Code"]).copy()
    owners["Plant Code"] = owners["Plant Code"].astype(int)
    owners["Generator ID"] = owners["Generator ID"].astype(str).str.strip()
    nuclear_keys = set(zip(generators["Plant Code"], generators["Generator ID"]))
    owners = owners.loc[
        [(plant, generator) in nuclear_keys for plant, generator in zip(owners["Plant Code"], owners["Generator ID"])]
    ].copy()
    owners["Owner Name"] = owners["Owner Name"].astype(str).str.split().str.join(" ")
    owners["Percent Owned"] = pd.to_numeric(owners["Percent Owned"], errors="raise")
    owned = owners.groupby(["Plant Code", "Generator ID"], sort=False)
    records = []
    # Use dictionaries because EIA's column names contain spaces.
    for generator in generators.to_dict("records"):
        key = (generator["Plant Code"], generator["Generator ID"])
        if key in owned.groups:
            group = owned.get_group(key)
            total = float(group["Percent Owned"].sum())
            scale = 100 if abs(total - 1) < 0.001 else 1 if abs(total - 100) < 0.05 else None
            if scale is None:
                raise ValueError(f"EIA owner shares sum to {total} for {year} {key}")
            source_rows = [(str(r["Owner Name"]), float(r["Percent Owned"]) * scale)
                           for r in group.to_dict("records")]
            ownership_method = "eia_owner_worksheet"
        else:
            source_rows = [(generator["Utility Name"], 100.0)]
            ownership_method = "eia_operator_sole_owner_convention"
        for owner_name, share in source_rows:
            records.append({
                "survey_year": year,
                "nrc_status_unit_name": generator["nrc_status_unit_name"],
                "eia_plant_code": generator["Plant Code"],
                "eia_plant_name": generator["Plant Name"],
                "eia_generator_id": generator["Generator ID"],
                "eia_operator_name": generator["Utility Name"],
                "eia_owner_name": owner_name,
                "ownership_pct": share,
                "ownership_method": ownership_method,
                "source_url": f"https://www.eia.gov/electricity/data/eia860/archive/xls/eia860{year}.zip",
            })
    out = pd.DataFrame(records)
    totals = out.groupby(["survey_year", "eia_plant_code", "eia_generator_id"]).ownership_pct.sum()
    if not totals.between(99.95, 100.05).all():
        raise ValueError(f"EIA nuclear ownership totals differ from 100 in {year}")
    return generators, out


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    owner_parts = []
    unit_counts = {}
    for year in range(2018, 2024):
        entry = manifest[str(year)]
        path = ROOT / entry["raw_path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"EIA-860 {year} raw hash mismatch")
        generators, owners = rows_for_year(year, path)
        unit_counts[str(year)] = len(generators)
        owner_parts.append(owners)
    all_owners = pd.concat(owner_parts, ignore_index=True)
    all_owners.to_csv(OUTPUT / "eia860_historical_nuclear_owners.csv", index=False)
    scrams = pd.read_csv(OUTPUT / "national_scram_candidates.csv", dtype={"docket": str})
    docket_map = pd.read_csv(OUTPUT / "scram_docket_eia_crosswalk.csv", dtype={"docket": str})
    events = scrams.merge(docket_map[["docket", "nrc_status_unit_name"]], on="docket", validate="many_to_one")
    events["survey_year"] = pd.to_datetime(events.event_date).dt.year
    event_owners = events.merge(
        all_owners,
        on=["survey_year", "nrc_status_unit_name"], how="left", validate="many_to_many",
    )
    event_owners["event_year"] = pd.to_datetime(event_owners.event_date).dt.year
    event_owners["ownership_timing_status"] = "annual_survey_requires_event_date_review"
    event_owners["ownership_override_source_url"] = ""
    # EIA's year-end survey already reflects these transactions. For events
    # before the closing date, use the prior year's shares and keep the
    # transaction filing as the date-specific corroboration.
    exelon_spin_units = set(all_owners.loc[
        all_owners.survey_year.eq(2022)
        & all_owners.eia_owner_name.eq("Constellation Nuclear"),
        "nrc_status_unit_name",
    ])
    overrides = [
        (2021, "2021-08-06", CENG_UNITS, 2020, CENG_TRANSFER_SOURCE,
         "prior_survey_plus_dated_ceng_transfer"),
        (2022, "2022-02-01", exelon_spin_units, 2021,
         EXELON_SPIN_SOURCE, "prior_survey_plus_dated_exelon_spin"),
    ]
    for event_year, cutoff, units, source_year, source_url, status in overrides:
        affected = events.loc[
            events.survey_year.eq(event_year)
            & events.event_date.lt(cutoff)
            & events.nrc_status_unit_name.isin(units),
            ["event_id", "event_date", "nrc_status_unit_name"],
        ].drop_duplicates("event_id")
        for item in affected.itertuples(index=False):
            prior = all_owners.loc[
                all_owners.survey_year.eq(source_year)
                & all_owners.nrc_status_unit_name.eq(item.nrc_status_unit_name)
            ]
            if prior.empty:
                raise ValueError(f"No {source_year} EIA owner rows for {item.event_id}")
            original = events.loc[events.event_id.eq(item.event_id)].iloc[0].to_dict()
            replacement = prior.assign(**{
                key: value for key, value in original.items()
                if key not in prior.columns and key != "survey_year"
            })
            replacement["event_year"] = event_year
            replacement["ownership_timing_status"] = status
            replacement["ownership_override_source_url"] = source_url
            event_owners = event_owners.loc[~event_owners.event_id.eq(item.event_id)]
            event_owners = pd.concat([event_owners, replacement], ignore_index=True)
    event_owners = event_owners.sort_values(["event_date", "event_id", "eia_owner_name"])
    totals = event_owners.groupby("event_id").ownership_pct.sum()
    if not totals.between(99.95, 100.05).all():
        raise ValueError("Event owner shares do not sum to 100 after dated overrides")
    event_owners.to_csv(OUTPUT / "scram_event_eia860_owner_candidates.csv", index=False)
    missing = event_owners.loc[event_owners.eia_owner_name.isna(), ["event_id", "docket", "reactor", "event_date"]]
    summary = {
        "survey_year_unit_counts": unit_counts,
        "owner_rows": len(all_owners),
        "scram_candidates": len(scrams),
        "scram_candidates_without_annual_owner": int(missing.event_id.nunique()),
        "missing_event_ids": missing.event_id.unique().tolist(),
        "source_hashes": {year: entry["sha256"] for year, entry in manifest.items()},
    }
    (OUTPUT / "eia860_historical_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "source_hashes"}, indent=2))


if __name__ == "__main__":
    main()
