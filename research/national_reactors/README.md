# National reactor candidate universe

Run from the repository root after installing the project's Python dependencies:

```powershell
python -m src.ingest.nrc 2018 2019 2020 2021 2022 2023
python -m research.national_reactors.build_universe
python -m research.national_reactors.build_eia_ownership --fetch
python -m research.national_reactors.ingest_eia860
python -m research.national_reactors.build_historical_eia_ownership
python -m research.national_reactors.build_national_tickers
python -m research.national_reactors.audit_ticker_coverage
python -m research.national_reactors.audit_owner_continuity
python -m research.national_reactors.review_scram_notices
python -m research.national_reactors.review_near_full_cases
python -m research.national_reactors.audit_publication_clock
python -m research.national_reactors.collect_national_prices
python -m research.national_reactors.study_national_equities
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

`audit_ticker_coverage` checks ownership-share joins and the original PJM
mapping, then writes event-date and unresolved research queues. The
`audit_owner_continuity` script compares those joins with adjacent EIA-860 annual
surveys and flags name changes and transactions without claiming event-time
legal certainty. The NRC notice review and publication-clock audit save source snapshots under ignored
`data/raw/nrc/` and keep physical onset, NRC receipt, and first-public time
separate. The publication audit reads and hash-checks the pinned local pages.
`review_near_full_cases` screens the 125 near-full narratives for affirmative
trip and possible cause text; its supported subset remains a heuristic
candidate rather than a human-confirmed unplanned-event set.
The national price collector pins a daily Yahoo Finance/yfinance
snapshot and explicitly excludes reused historical `EE`; the daily study
uses that snapshot to screen physical-date stock returns. See
`data/curated/national-reactors/national_equity_daily_report.md`. It is not
an announcement-time or causal trading test.
[`OPEN_ITEMS.md`](OPEN_ITEMS.md) lists the specific remaining evidence needed
for a point-in-time national equity test.
