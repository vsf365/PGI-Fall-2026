# Adjacent-year EIA owner-share audit

`python -m research.national_reactors.audit_owner_continuity` compares each
of 463 national event-owner rows with the same plant, generator, and exact
owner name in the prior and following annual EIA-860 surveys, when available.
It writes `event_owner_annual_continuity.csv` and a JSON summary. This is a
retrospective consistency check, **not** legal proof of the owner at the
event time.

| Comparison outcome | Event-owner rows |
| --- | ---: |
| Both adjacent annual surveys agree | 260 |
| One adjacent annual survey agrees | 152 |
| Adjacent annual survey disagrees or owner name absent | 28 |
| Dated transaction override already used | 3 |
| No adjacent survey observation | 20 |

All 28 disagreement rows fall into previously identified transition or
rename families: Exelon Power/Generation/Nuclear to Constellation, EDF's
interest in CENG, and FirstEnergy Nuclear Generation to Energy Harbor.
These are **review flags**, not 28 new detected sales. The three rows with
dated overrides already use separate transaction evidence. The 20 rows
without adjacent observations are the four owner shares of Vogtle 3 across
five 2023 candidate events; that unit has no prior operating-unit owner row
in the 2018–2022 annual source used here.

The [EIA-860 archives](https://www.eia.gov/electricity/data/eia860/)
identify the annual survey source. Existing [merchant-owner research](../../../research/national_reactors/ticker_merchant.md)
documents the EDF, Energy Harbor, and Constellation changes; the
[regulated-owner research](../../../research/national_reactors/ticker_regulated.md)
documents the related parent tickers. Adjacent annual agreement can miss a
sale and reversal within a year, or a change between the event and survey
reference date. The provisional ticker links therefore remain provisional.

`provisional_ticker_continuity_queue.csv` attaches this check to the 147
regulated-owner ticker links requiring event-date review across 127 events.
Both adjacent surveys agree for 93 rows; one available adjacent survey agrees
for 49; five Vogtle 3 rows have no neighbor. None of the 147 has an adjacent
survey disagreement. This supports annual owner-name continuity, while the
parent-company ticker connection still needs event-date evidence.
