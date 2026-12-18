# NRC event clocks: national audit

Run `python -m research.national_reactors.audit_publication_clock` from the repository root. The script checks the SHA-256 digest of every pinned NRC report in `data/raw/nrc/national-notices`, parses the matched event's notification fields, reconciles with `national_scram_notice_review.csv`, and reproduces `publication_clock_audit.csv` and `publication_clock_summary.json` without network access.

## Coverage

| Clock | Verified events | Meaning |
| --- | ---: | --- |
| NRC receipt | 260/260 | The report's **Notification Date/Time**: when NRC was notified. |
| First public posting | 0/260 | No source in this archive establishes the first moment this event was visible to an outside trader. |

The 260 include 63 PJM and 197 outside-PJM candidates. The 40 receipt timestamps in the earlier equity audit agree with this independent parse. In 70 cases the matched report page's calendar date precedes the event's NRC receipt date; that page date plainly cannot serve as the event's first-public date. The national notice review also found 219 legacy ledger URL dates that do not match the report page containing the event. Some archived pages contain revisions, so their current text may differ from the initial publication.

## Interpretation for a trading test

The event's physical onset, the NRC's receipt, and a public release are three distinct clocks. The report URL date, `Last Update Date`, `EN Revision Imported Date`, the time this audit retrieved a page, and the NRC receipt time do **not** establish the first public posting. `first_public_utc` stays blank in the audit for every event. A historical strategy that enters precisely at NRC receipt is a *receipt-clock sensitivity test*, not a verified publicly executable strategy. To claim a public-availability backtest, obtain timestamped historical NRC RSS items, first-party publication logs, or time-stamped third-party archival captures that contain the specific event; record the source, time zone, and capture bounds for each event.

The [NRC's event-report archive](https://www.nrc.gov/documents-reports/document-collections/events-reports-associated-with/event-notification-reports) displays Notification Date/Time and daily report pages but no event-level historical posting time. An [NRC information-collection statement](https://downloads.regulations.gov/NRC-2022-0145-0006/content.pdf#page=2) explicitly describes the Headquarters Operations Officer uploading reports to the public event-notification website, a dissemination step distinct from receiving a report. The NRC [listed a Daily Event Report RSS feed](https://www.nrc.gov/public-involve/listserver.html), but a present feed or a page's current HTTP metadata cannot reconstruct the first-public time of events from 2018–2023. The separate five-business-day hold described for *Agreement State* notifications does not establish timing for these power-reactor events.

An exploratory [Wayback CDX](https://web.archive.org/cdx/search/cdx) check of
18 report pages sampled across 2018–2023 found no same-day capture. For the
June 4, 2018 Braidwood report, the earliest returned legacy-page capture was
December 12, 2019. A capture would supply an upper bound on availability,
not the first publication moment; these delayed captures do not provide a
usable trade clock. This was a spot check, not an exhaustive archive search.
