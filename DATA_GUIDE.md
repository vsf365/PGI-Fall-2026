# Where the project data lives

## Where are the equity tickers?

For a quick answer by outage, open
[`event_coverage.csv`](data/curated/equity-mapping/event_coverage.csv): its
`public_tickers` column lists the stocks mapped to each of the **40 reviewed
PJM trips**. It is blank for the 11 trips without a defensible public stock.
The 29 mapped trips use EXC, CEG, PEG, BRK.B, AEP, D, and TLNE; a trip can
have more than one ticker because a reactor can have co-owners.

For the evidence behind a ticker, use
[`exposures.csv`](data/curated/equity-mapping/exposures.csv). Each row is an
operator, owner, parent, or security relationship. Rows for listed securities
have `ticker`, `security_id`, `valid_from`, `valid_to`, and source-document
fields. **Do not treat every row as a stock**: direct owners and operators often
have blank `ticker` values. For a dated stock-return row, use
[`issuer_event_returns.csv`](data/curated/equity-event-study/issuer_event_returns.csv).

The new EIA ownership files contain **legal owner names and shares, not stock
tickers**. They are from an August 2025 release and cannot establish the owner
or listed parent on a 2018–2023 outage date. The existing dated equity map
covers 20 reactor dockets. The broader national
[`scram_event_ticker_coverage.csv`](data/curated/national-reactors/scram_event_ticker_coverage.csv)
now gives **research ticker candidates** for 260 scram candidates at 89 dockets,
with `supported_tickers` and `provisional_tickers` kept separate. This broader
file has not received the event-by-event review of the 40-trip equity map.

## File map

| File | One row represents | Main contents |
| --- | --- | --- |
| [`status_unit_inventory.csv`](data/curated/national-reactors/status_unit_inventory.csv) | One NRC reported unit name | First and last daily report, low-power days, abrupt-drop count; 102 names across 2018–2023. |
| [`abrupt_power_drops.csv`](data/curated/national-reactors/abrupt_power_drops.csv) | One day with a large change between consecutive NRC readings | Prior and new reported power percentages. A candidate, not proof of an unplanned outage or its exact onset. |
| [`low_power_episodes.csv`](data/curated/national-reactors/low_power_episodes.csv) | One run of daily reports at 20% power or less | Start, end, and minimum reported power. Includes planned outages. |
| [`national_scram_candidates.csv`](data/curated/national-reactors/national_scram_candidates.csv) | One NRC scram candidate | `event_id`, eight-digit `docket`, notice URL, PJM scope and existing-study exclusion. 260 candidates. |
| [`scram_docket_inventory.csv`](data/curated/national-reactors/scram_docket_inventory.csv) | One docket in that scram ledger | Candidate count and whether the docket is in the existing equity map. 89 dockets. |
| [`eia_ownership_snapshot.csv`](data/curated/national-reactors/eia_ownership_snapshot.csv) | One EIA unit-owner share | EIA plant, generator, operator, legal owner, percentage, and 2025 source date. 157 rows covering 94 operable units. No ticker. |
| [`nrc_eia_unit_crosswalk.csv`](data/curated/national-reactors/nrc_eia_unit_crosswalk.csv) | One NRC daily-status name | Matching EIA plant and generator, or an explicit unmatched status. River Bend's two NRC names link to one EIA unit. |
| [`scram_docket_eia_crosswalk.csv`](data/curated/national-reactors/scram_docket_eia_crosswalk.csv) | One scram docket | NRC unit name and EIA unit match. 84 of 89 dockets match the 2025 EIA table. |
| [`scram_docket_eia_ownership_links.csv`](data/curated/national-reactors/scram_docket_eia_ownership_links.csv) | One docket-owner share, or an unmatched docket | Convenient national docket-to-2025-owner join. **No historical ticker assignment.** |
| [`eia860_historical_nuclear_owners.csv`](data/curated/national-reactors/eia860_historical_nuclear_owners.csv) | One nuclear unit-owner share in one annual EIA-860 survey | 2018–2023 owner names, plant codes, and shares. Survey year is not a legal transfer or publication timestamp. |
| [`scram_event_eia860_owner_candidates.csv`](data/curated/national-reactors/scram_event_eia860_owner_candidates.csv) | One scram candidate and annual EIA owner share | Retrospective ownership starting point, with explicit transfer overrides where sourced. |
| [`owner_ticker_research.csv`](data/curated/national-reactors/owner_ticker_research.csv) | One researched owner-parent/security relationship or no-stock outcome | Source URL, ticker if applicable, dates, and research status. Includes names in current and historical EIA files. |
| [`nrc_status_unit_ticker_directory.csv`](data/curated/national-reactors/nrc_status_unit_ticker_directory.csv) | One NRC reported name and owner in its latest available source snapshot | Owner share and a ticker candidate at that snapshot date for all 102 NRC names. The source vintage varies by unit; **not an event-date map**. |
| [`scram_event_ticker_links.csv`](data/curated/national-reactors/scram_event_ticker_links.csv) | One event-owner-ticker research link | Owner share, parent, ticker, source, and `ticker_status`. May have more than one candidate for an indirect owner. |
| [`scram_event_ticker_coverage.csv`](data/curated/national-reactors/scram_event_ticker_coverage.csv) | One national scram candidate | Separate supported and provisional ticker lists plus no-stock and unresolved counts. **Not an unplanned-event or trading sample.** |
| [`ticker_comparison_existing_pjm.csv`](data/curated/national-reactors/ticker_comparison_existing_pjm.csv) | One of the 40 reviewed PJM trips | Comparison of broad candidate mapping with the existing reviewed `public_tickers`. |
| [`ticker_audit_report.md`](data/curated/national-reactors/ticker_audit_report.md) | National ticker mapping audit | Consistency results and event-date/unresolved review queues; 127 candidate events still have provisional links. |
| [`event_owner_annual_continuity.csv`](data/curated/national-reactors/event_owner_annual_continuity.csv) | One event-owner share | Comparison with adjacent annual EIA-860 surveys; annual agreement is not event-time legal proof. |
| [`provisional_ticker_continuity_queue.csv`](data/curated/national-reactors/provisional_ticker_continuity_queue.csv) | One regulated event-owner ticker needing event-date review | Adjacent annual shares plus SEC endpoint links for the 147 provisional owner rows. |
| [`publication_clock_audit.csv`](data/curated/national-reactors/publication_clock_audit.csv) | One national scram candidate | Physical event, NRC receipt, source snapshot, and separate first-public field. A blank public field is unknown, not receipt time. |
| [`national_scram_notice_review.csv`](data/curated/national-reactors/national_scram_notice_review.csv) | One national scram candidate | Matched NRC event-notice evidence and conservative initial-power/plannedness triage. |
| [`national_near_full_case_review.csv`](data/curated/national-reactors/national_near_full_case_review.csv) | One of 125 near-full notice candidates | Affirmative trip/cause text screen, explicit retractions and planned-activity cases; text-supported still needs human verification. |
| [`national_price_coverage.json`](data/curated/national-reactors/national_price_coverage.json) | One researched stock symbol | Daily adjusted-close coverage and unavailable or reused historical tickers. |
| [`national_issuer_daily_returns.csv`](data/curated/national-reactors/national_issuer_daily_returns.csv) | One priced candidate event and owner ticker | Physical-date aligned and following-session stock returns versus SPY/XLU. This is a hindsight screen, not a trading return. |
| [`national_price_missing.csv`](data/curated/national-reactors/national_price_missing.csv) | One event/ticker with no usable daily bars | Explicit price-history gaps. |
| [`reactor_universe.csv`](data/curated/equity-mapping/reactor_universe.csv) | One of the 20 PJM reactor dockets with eligible trips | Reactor name, event count, event dates, estimated lost MW. **No ticker column.** |
| [`events_to_map.csv`](data/curated/equity-mapping/events_to_map.csv) | One eligible PJM trip | Event date, onset, docket, lost MW, notice URL. |
| [`event_coverage.csv`](data/curated/equity-mapping/event_coverage.csv) | One eligible PJM trip | **Fastest ticker lookup:** `public_tickers`, mapping status, and direct-owner share total. |
| [`exposures.csv`](data/curated/equity-mapping/exposures.csv) | One dated owner, parent, or security relationship | Source-backed ownership percentages, corporate chain, ticker where applicable, and effective dates. This is the detailed equity map. |
| [`notices.csv`](data/curated/equity-event-study/notices.csv) | One mapped-study NRC notice | Physical onset, NRC receipt, audited notice source, and public-posting fields. Public posting remains unverified. |
| [`issuer_event_returns.csv`](data/curated/equity-event-study/issuer_event_returns.csv) | One trip and mapped ticker | Daily stock return and SPY/XLU comparisons across prior, receipt-aligned, next, and first-full-session windows. |

The ticker study has a [mapping report](data/curated/equity-mapping/report.md)
and an [event-study report](data/curated/equity-event-study/report.md). The
[national report](data/curated/national-reactors/report.md) explains the
broader outage candidates and the EIA ownership join. The
[national equity screen](data/curated/national-reactors/national_equity_daily_report.md)
explains the broader daily-price results and their timing limits. The
[`research/equity_mapping/`](research/equity_mapping/README.md),
[`research/equity_event_study/`](research/equity_event_study/README.md), and
[`research/national_reactors/`](research/national_reactors/README.md) READMEs
give rebuild commands.

## How to join the files

- Use `event_id` between `events_to_map.csv`, `event_coverage.csv`,
  `notices.csv`, and `issuer_event_returns.csv`.
- Use the **eight-digit text** `reactor_id`/`docket` between the equity map and
  the national scram files. Preserve its leading zero, including when loading
  CSVs with pandas (`dtype={"reactor_id": str}` or `dtype={"docket": str}`).
- Use `nrc_status_unit_name` to join national NRC daily-status names to
  EIA units; use `(eia_plant_name, eia_generator_id)` to join EIA owner rows.
- Keep physical onset, NRC receipt, public posting, and stock trading time
  distinct. The NRC `Notification Time` in these files is agency receipt,
  not a verified public release time.
- Use `scram_event_ticker_coverage.csv` for national candidate screening. For
  the original 40 reviewed PJM events, `event_coverage.csv` and `exposures.csv`
  remain the source-backed event-date map. A `provisional_ticker` needs review
  at that event date before it enters a trading test.

## Other project outputs

The [`data/curated/pilot/`](data/curated/pilot/) development and validation
folders contain the reviewed PJM event ledgers, hourly electricity-price
panels, coverage checks, and input manifests. The
[`perfect-info-trip-forecast` report](data/curated/perfect-info-trip-forecast/report.md)
tests the electricity-price forecast question. The
[`strat/output` report](strat/output/report.md) summarizes the electricity
strategy backtests. The [owner-stock momentum report](strat/momentum/output/report.md)
tests five price-momentum rules on a fixed reactor-owner basket and records
the timing, benchmark, and concentration checks. Its monthly returns and
machine-readable results are in [`strat/momentum/output/`](strat/momentum/output/).
The [non-event PJM day-ahead spread study](strat/da_rt/README.md) tests
lagged-price INC/DEC signals across 2018–2023, with block-level trades and
stress checks in [`strat/da_rt/output/`](strat/da_rt/output/).
The [power-price equity study](strat/power_equity/README.md) tests whether
published PJM day-ahead price surprises predict next-open PEG returns relative
to XLU, with CEG as a shorter corroboration check. Its daily decisions and
results are in [`strat/power_equity/output/`](strat/power_equity/output/).
Source snapshots under `data/raw/` are ignored by Git;
tracked curated tables and `data/manifests/` record the derived outputs and
source provenance.
