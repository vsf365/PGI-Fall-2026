# National scram ticker audit

Run `python -m research.national_reactors.audit_ticker_coverage` from the repository root to regenerate the audit queues and summary. This audit reads the existing national candidate and ticker files; it does not promote any provisional mapping.

## What was checked

- The 260 candidate events cover 89 NRC reactor dockets and produce 463 distinct event–EIA owner rows. Each event's EIA ownership percentages total 100%. Every owner row in `scram_event_ticker_links.csv` agrees with its corresponding row in `scram_event_eia860_owner_candidates.csv`, including the EIA survey year and any dated ownership override.
- Every listed ticker candidate has a source URL, and all 70 EIA owner names seen on these event dates appear in `owner_ticker_research.csv`. The ticker source is evidence for the corporate relationship; this audit does not assume that a 2018 or 2023 filing proves every intervening event date.
- All 40 originally reviewed PJM events have the same *combined supported plus provisional ticker set* as `data/curated/equity-mapping/event_coverage.csv`. Only 35 match using supported tickers alone, because AEP or D is still provisional for five events in the national mapping. The original 40-event exposure file remains the reviewed source for that subset.
- The owner join uses the event year's [annual EIA-860 owner data](https://www.eia.gov/electricity/data/eia860/) except three rows with a dated Constellation/Exelon ownership adjustment. An annual survey describes its reporting year; it does not by itself establish the owner at the hour of a scram.

## Ticker coverage

| Event class | Count |
| --- | ---: |
| Supported ticker only | 89 |
| Provisional ticker only | 122 |
| Both supported and provisional | 5 |
| No listed ticker candidate | 44 |
| **Total** | **260** |

The 44 events with no listed candidate are not automatically failed mappings. Some have only public, municipal, cooperative, or otherwise unlisted owners. Their EIA owner rows remain in the link file. The two Millstone Unit 3 events below have an unresolved *additional* owner but do have Dominion as a provisional listed owner, so they are not in the 44.

## Event-date review still required

`ticker_event_date_review_queue.csv` lists 17 regulated EIA owner names linked to listed parents using historical and later SEC endpoints. These account for 147 owner rows across 127 events. Their `endpoint_supported_requires_event_review` status is intentional. In particular, Duke Energy, Southern Company, NextEra, Entergy, AEP, Dominion, and the other parent relationships need event-date evidence before their tickers are treated as independently verified historical exposures. The first and last affected event dates and source links are in the queue.

The [adjacent-year EIA audit](event_owner_annual_continuity_report.md)
finds matching neighboring owner shares for 142 of those 147 rows; the other
five are new Vogtle 3 rows without an adjacent survey. This checks annual
owner-name continuity but does not establish the listed parent at the exact
event time.

Separately, 460 of 463 owner rows carry `annual_survey_requires_event_date_review`. A same-year EIA survey can miss an intra-year sale. The two Constellation Energy Nuclear Group transfer rows and one Exelon spin row already use dated adjustments. The [November 2023 NRG filing](https://www.sec.gov/Archives/edgar/data/1013871/000110465923113388/tm2329536d1_8k.htm) illustrates why the event date matters: NRG sold its 44% South Texas Project interest to Constellation on November 1, 2023. A current ownership page would give the wrong answer for an earlier event.

`ticker_unresolved_queue.csv` records two Millstone Unit 3 events (`2020:12`, `2020:15`). EIA assigns 1.73% to Green Mountain Power. The candidate ENB is an indirect corporate lineage, so the audit leaves it unresolved rather than calling it a tradable owner exposure. [Enbridge sold its Noverco interest on December 30, 2021](https://www.enbridge.com/media-center/news/details?id=123704&lang=en); the 2023 Millstone candidate therefore no longer carries ENB. The Dominion stake at these events remains a separate provisional D link.

The ticker file also has 146 listed owner rows with a blank exchange field. Eight AEP event-owner rows now carry the [dated NYSE-to-Nasdaq transfer](https://www.sec.gov/Archives/edgar/data/4904/000000490420000069/aep-20200915.htm). The remaining blank exchange metadata should be completed and historically checked before using it for a price join. A ticker symbol alone can change or be reused; security identity and listing period matter.

## Interpretation

This audit checks internal consistency and exposes historical verification work. It does **not** establish that all 260 events have a point-in-time investable equity mapping, that every candidate was an unplanned outage, or that a market reaction occurred. Use only dated, verified parent securities in a strict event study; retain provisional and unresolved links as a sensitivity analysis or review queue.
