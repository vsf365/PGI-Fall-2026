# National reactor candidate universe

Run from the repository root after installing the project's Python dependencies:

```powershell
python -m src.ingest.nrc 2018 2019 2020 2021 2022 2023
python -m research.national_reactors.build_universe
python -m research.national_reactors.build_eia_ownership --fetch
python -m research.national_reactors.ingest_eia860
python -m research.national_reactors.build_historical_eia_ownership
python -m research.national_reactors.build_national_tickers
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

`build_eia_ownership --fetch` pins EIA's August 20, 2025 reactor ownership
table and writes owner-share rows plus explicit EIA/NRC unit and scram-docket
crosswalks. After the HTML is pinned locally, rerun without `--fetch`. Its
owner names are a later snapshot and cannot be substituted for the dated
equity exposures in `data/curated/equity-mapping/`.

`ingest_eia860` pins the 2018–2023 annual EIA-860 archives. The historical
builder extracts nuclear generator/owner shares and joins the 260 scram
candidates to their survey-year owner rows. It uses dated NRC/SEC transfer
evidence to correct the 2021 CENG and early-2022 Exelon snapshot boundaries.
The ticker builder combines the sourced owner research in
`ticker_regulated.csv`, `ticker_merchant.csv`, and `ticker_public.csv` into
`owner_ticker_research.csv`, `scram_event_ticker_links.csv`, and
`scram_event_ticker_coverage.csv`. `nrc_status_unit_ticker_directory.csv`
lists owner shares and snapshot-date ticker candidates for every NRC name.
`ticker_comparison_existing_pjm.csv`
checks the 40 original PJM events against the reviewed equity map. Research
candidate tickers are kept separate from the reviewed dated exposures.
