# National U.S. reactor outage candidates, 2018–2023

## Source and purpose

The [NRC Power Reactor Status Reports](https://www.nrc.gov/reading-rm/doc-collections/event-status/reactor-status/index)
cover operating U.S. commercial reactors and provide historical daily reports.
The repository's existing NRC ingester downloaded the six annual raw `ReportDt|Unit|Power`
files. The [EIA nuclear outage page](https://www.eia.gov/nuclear/outages/)
displays the same underlying NRC information in an interactive national view.
This is a source for nationwide **daily reactor power**, not a complete list of
timestamped, unplanned outage announcements.

The existing NRC scram candidate ledger spans the same years and includes the
NRC docket and event-notice URL. The [NRC data catalog](https://www.nrc.gov/documents-reports/nrc-data)
also describes its operating-reactor scram dataset. That dataset captures
scrams; it does not enumerate every partial derating or planned outage.

## Extracted coverage

| Measure | Count | Interpretation |
| --- | ---: | --- |
| Daily unit observations | 209,912 | NRC annual power-status rows |
| Distinct reported unit names | 102 | Names across six years, not yet a validated count of unique physical reactors |
| Abrupt 90%-to-50%-or-less daily drops | 618 | Candidate report days, not confirmed unplanned events |
| Of those, drops to 20% or less | 440 | More severe candidate report days |
| Contiguous low-power episodes at 20% or less | 769 | Includes planned and unplanned outages |
| Existing NRC scram candidates | 260 | 89 distinct reactor dockets |
| Scram-candidate dockets already in the equity map | 20 | The earlier PJM study's mapped reactors |
| Scram-candidate dockets still to map | 69 | Additional nationwide mapping candidates |

The earlier study selected 40 eligible PJM trips from the 260 candidate ledger.
There are 197 candidates with `outside_pjm` scope; the prior exclusion accounting
puts 193 into the `outside_pjm` exclusion category and four into other
exclusion categories. These have **not** all received the same unplanned,
near-full-power review as the 40 selected PJM trips. See
[`scram_docket_inventory.csv`](scram_docket_inventory.csv) for the 69 additional
dockets and [`national_scram_candidates.csv`](national_scram_candidates.csv) for
individual notices.

The daily power series broadens the search beyond scrams. For example,
[`abrupt_power_drops.csv`](abrupt_power_drops.csv) shows Braidwood 1 at 100% on
the June 4, 2018 report and 0% on the June 5 report. Its
[NRC event notice](https://www.nrc.gov/reading-rm/doc-collections/event-status/event/2018/20180604en#en53443)
gives an event time of 09:20 CDT on June 4. The next day's report caught the
physical change; it did not reveal the event time in advance.

## Time and classification limits

An [archived 2018 daily page](https://www.nrc.gov/documents-reports/document-collections/events-reports-associated-with/power-reactor-status-reports/2018/20180630ps)
states that the NRC collects status readings between 4 and 8 a.m. Eastern.
`ReportDt` in the annual file is a **date label**; its midnight display must
not be used as an observation or publication timestamp. The annual files do
not establish when each report first appeared publicly. The
[EIA outage page](https://www.eia.gov/nuclear/outages/) warns that weekend and
holiday data are typically available on the following weekday. The historical
daily pages can include comments such as “REFUELING OUTAGE,” but those archived
comments are not proof of what was visible to a trader at a specific past time.

A 90%-to-50% change occurred sometime between two report readings. Planned
refueling, maintenance, weather-related reductions, and unexpected trips can
all satisfy that numerical rule. A short trip and restart between readings can
be missed entirely. Exact onset, first public disclosure, plannedness, and
lost megawatts therefore require separate evidence. The curated files leave
these as **candidate** records rather than tradable signals.

## General mapping needed for equities

### EIA ownership-table join added

The [EIA reactor ownership table](https://www.eia.gov/nuclear/reactors/ownership.php)
was released August 20, 2025 and covers operable reactors. EIA says it will
no longer update that page because the information is in the annual
[EIA-860 files](https://www.eia.gov/electricity/data/eia860/). We pinned the
HTML with a SHA-256 hash in `data/manifests/eia_reactor_ownership.json` and
parsed **157 owner-share rows** for **94 distinct EIA units**. Owner shares sum
to 100% for every listed unit.

An explicit checked crosswalk links all 94 EIA units to the NRC status
inventory. They occupy **95 NRC name rows** because `River Bend 1` became
`River Bend Station 1` during the sample. Seven historical NRC names are
absent from the EIA page: Duane Arnold, Indian Point 2 and 3, Oyster Creek,
Palisades, Pilgrim 1, and Three Mile Island 1. The separate scram ledger has
89 dockets; **84 link to this EIA page**, while the other five are Duane
Arnold, Indian Point 2 and 3, Palisades, and Pilgrim. All **20** dockets in
the existing dated equity map also link to the EIA table.

The generated [`eia_ownership_snapshot.csv`](eia_ownership_snapshot.csv)
keeps each operator, legal owner, and ownership percentage. The
[`nrc_eia_unit_crosswalk.csv`](nrc_eia_unit_crosswalk.csv) joins daily-status
names to EIA units, and
[`scram_docket_eia_ownership_links.csv`](scram_docket_eia_ownership_links.csv)
joins scram dockets to those owners. Unmatched units remain explicit blank
owner rows. These EIA names and shares are a **2025 source snapshot**, not
proof of ownership on a 2018–2023 event date, and they are not stock tickers.
For example, a 2025 Constellation owner row cannot replace the pre-spin
Exelon exposure in the dated PJM equity map. Historical annual EIA-860 files
and dated company documents are needed for event-date validation.

### Historical owner and ticker research added

The [annual EIA-860 archives](https://www.eia.gov/electricity/data/eia860/)
for 2018–2023 now supply **981 nuclear unit-owner-year rows**. The pinned
ZIP hashes and retrieval times are in `data/manifests/eia860_national.json`.
[`eia860_historical_nuclear_owners.csv`](eia860_historical_nuclear_owners.csv)
includes the seven historical units absent from EIA's 2025 page. All **260**
national scram candidates join to at least one survey-year owner in
[`scram_event_eia860_owner_candidates.csv`](scram_event_eia860_owner_candidates.csv),
and owner shares sum to 100% for each candidate. A survey-year record alone
does not establish the legal owner on every date in that year.

Research files for [regulated owners](../../../research/national_reactors/ticker_regulated.md),
[merchant owners](../../../research/national_reactors/ticker_merchant.md), and
[public/cooperative owners](../../../research/national_reactors/ticker_public.md)
trace 73 exact EIA owner names to a listed parent, a no-direct-stock outcome,
or an explicit uncertainty. These cover all 57 names on the 2025 EIA page and
all 70 names attached to a 2018–2023 scram candidate. The combined
[`owner_ticker_research.csv`](owner_ticker_research.csv) keeps source URLs,
effective intervals where supported, and evidence status.

[`scram_event_ticker_coverage.csv`](scram_event_ticker_coverage.csv) is the
national event-level lookup. Of 260 **candidate** scrams, 94 have at least
one dated, sourced ticker link, 127 have at least one provisional ticker link,
and 44 have no suggested ticker; these groups overlap where a unit has
co-owners. Two candidates still have an unresolved *indirect* Green Mountain
Power interest. The detailed owner/share rows and source status are in
[`scram_event_ticker_links.csv`](scram_event_ticker_links.csv).
The new ticker research is not a validated 260-event equity backtest:
outside-PJM scrams still need unplanned-event review and first-public times.
For a reactor-name lookup, the
[`nrc_status_unit_ticker_directory.csv`](nrc_status_unit_ticker_directory.csv)
shows owner shares and ticker candidates at the **latest available owner
snapshot** for all 102 NRC reported names. That snapshot year varies by unit;
`River Bend 1` is an alias of `River Bend Station 1`, and Vogtle 4 uses the
later 2025 EIA table because it has no operable annual EIA-860 row through
2023. At least one ticker candidate appears for 86 names; the other 16 have
no directly listed owner at the selected snapshot. This directory is not an
event-date equity assignment.

The annual join explicitly restores EDF's pre-August 2021 CENG co-ownership
for a March 2021 Calvert Cliffs event and restores Exelon's pre-spin owner
name for January 2022 events. SEC/NRC documents also identify other
within-year changes: El Paso Electric stopped trading in July 2020; Talen's
new stock began OTC trading in June 2023; NRG sold its 44% South Texas stake
to Constellation in November 2023, although the 2025 EIA table still lists
NRG. Each of these has a source and interval in the merchant-owner research.
`EDF` is the historical Euronext Paris equity and was not a U.S. listed
security. Municipal, cooperative, state, and federal owners are recorded as
having no directly listed common stock. A ticker relationship is not a
reactor's contribution to its parent's earnings.

The broad candidate tickers agree with the existing reviewed PJM tickers for
all **40** events when both dated and provisional suggestions are included.
Only 35 match using the new map's strictly dated-supported category alone;
five AEP/D links are deliberately provisional because the broad review used
2018 and 2023 SEC filing endpoints rather than event-specific checks. See
[`ticker_comparison_existing_pjm.csv`](ticker_comparison_existing_pjm.csv).
The original dated [`exposures.csv`](../equity-mapping/exposures.csv) remains
the reviewed map for those 40 events.

### Subsequent audits and daily equity screen

The [ticker audit](ticker_audit_report.md) checks all 260 event-owner joins
and exposes the provisional event-date and unresolved-owner queues. The
[adjacent-year EIA audit](event_owner_annual_continuity_report.md) checks
all 463 event-owner rows against neighboring survey years and isolates
28 name/share disagreement rows in documented transition families. The
[NRC notice review](../../../research/national_reactors/NOTICE_REVIEW.md)
matched every candidate's event number to a pinned official report; 219
inherited URL dates pointed to a different report date. It preserves 40
previously confirmed near-full, unplanned PJM trips and triages 125
additional near-full scrams that still require case-level review. The
[follow-up text screen](national_near_full_case_review.csv) identifies 100
fault-and-trip candidates, 23 unresolved cases, a planned coastdown, and
one retraction missing from the old ledger. This remains heuristic evidence,
not a verified unplanned-event or onset-time label. The
[publication-clock audit](publication_clock_report.md) verifies NRC receipt
for all 260 but no historical first-public posting time.

The [national equity screen](national_equity_daily_report.md) prices 252
event/ticker candidate pairs, representing 216 events. Across 89 events
with strictly supported ticker links, the event-equal mean stock minus SPY
return on the physical-date-aligned session is −0.005 percentage points;
the bootstrap interval spans zero. The study also reports first-complete-
session outcomes after NRC receipt as a timing sensitivity. These are
retrospective daily outcomes, not a verified announcement-time trading test.

The next mapping work is:

1. Resolve each NRC daily-report unit name to an eight-digit NRC docket,
   including aliases, renames, and retirements. The scram candidate ledger now
   supplies 89 checked docket-to-status joins; daily-report units without a
   scram candidate still need docket IDs.
2. Connect each docket and unit to a dated EIA plant and generator, including
   its capacity. [EIA-860 detailed annual files](https://www.eia.gov/electricity/data/eia860/)
   contain plant, generator, and shared-owner records. Annual records need
   event-date checks around ownership changes.
3. Map each **legal owner and ownership share**, through its corporate parent,
   to a security that was actually listed on the event date. The operator is
   not necessarily the owner. The existing PJM map already handles 20 dockets,
   dated spin-offs, co-owners, and periods with no defensible listed security.
4. Keep the physical-event clock, NRC receipt clock, first-public clock, and
   trade clock as separate fields. Do not treat the daily report date or NRC
   receipt time as a verified public announcement time.

After mapping, first test the stock response to verified unplanned events by
issuer exposure and event size, with intraday prices around the earliest
verified public disclosure. Compare with appropriate market and industry
controls, company news, weather, and the price data's bid/ask spread. The
earlier 29-event issuer sample is too narrow and daily to settle whether a
short-lived announcement opportunity exists.

## Reproduction

From the repository root:

```powershell
python -m src.ingest.nrc 2018 2019 2020 2021 2022 2023
python -m research.national_reactors.build_universe
python -m research.national_reactors.build_eia_ownership --fetch
python -m research.national_reactors.ingest_eia860
python -m research.national_reactors.build_historical_eia_ownership
python -m research.national_reactors.build_national_tickers
```

`summary.json` records the raw snapshot path and SHA-256 for each year. The
script refuses to mix differing raw-file vintages for a year. The raw files
are retained locally rather than added to the curated CSVs.
