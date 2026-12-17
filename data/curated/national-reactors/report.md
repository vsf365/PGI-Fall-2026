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

1. Resolve each NRC daily-report unit name to an eight-digit NRC docket,
   including aliases, renames, and retirements. The scram candidate ledger
   supplies 89 dockets with event notices, but the daily-report name inventory
   is not yet fully joined to dockets.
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
```

`summary.json` records the raw snapshot path and SHA-256 for each year. The
script refuses to mix differing raw-file vintages for a year. The raw files
are retained locally rather than added to the curated CSVs.
