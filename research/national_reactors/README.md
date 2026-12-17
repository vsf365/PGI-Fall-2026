# National reactor candidate universe

Run from the repository root after installing the project's Python dependencies:

```powershell
python -m src.ingest.nrc 2018 2019 2020 2021 2022 2023
python -m research.national_reactors.build_universe
```

The first command saves immutable NRC annual power-status snapshots under
`data/raw/nrc/annual/`. The second reads those snapshots through the existing
`src.normalize.nrc` parser and writes `data/curated/national-reactors/`:

- `status_unit_inventory.csv`: reported unit names and their observed date spans.
- `abrupt_power_drops.csv`: consecutive daily reports changing from at least 90%
  to at most 50% power, with a flag for drops to at most 20%.
- `low_power_episodes.csv`: contiguous daily reports at or below 20% power.
- `national_scram_candidates.csv`: all 260 candidates from the existing
  2018–2023 NRC scram review ledger, retaining its scope and exclusion fields.
- `scram_docket_inventory.csv`: the candidate dockets, counts, and an explicit
  flag for dockets already in the PJM equity map.
- `summary.json`: counts and source paths and SHA-256 hashes.

The daily status data show reported power, not an exact outage onset, an
announcement timestamp, or whether a decline was planned. These files are
research candidates. The separate NRC event notices and historical daily
report pages must be reviewed before a candidate becomes an unplanned event.
For a trading study, capture and validate the first public information time.
The report explains the source and mapping limits in more detail.
