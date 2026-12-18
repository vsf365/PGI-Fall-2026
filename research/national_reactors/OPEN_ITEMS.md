# Evidence needed to finish the national equity test

The current outputs are a reproducible **retrospective daily screen**. They
do not support a historical public-information trading claim. The open items
below identify exactly which fields need stronger source evidence.

| Item | Current state | Evidence needed | Starting file |
| --- | --- | --- | --- |
| First public availability | 0 of 260 verified | Dated NRC publication logs, historical RSS items containing the event number, or contemporaneous timestamped third-party captures. Keep source, time zone, and revision history. | `publication_clock_audit.csv` |
| Near-full event classification | 40 existing PJM events reviewed; 100 additional fault-and-trip text candidates; 23 unresolved; one planned coastdown and one newly found retraction | Read each original narrative for planned test, physical onset, unit, loss magnitude, and advance announcements; have a reviewer record the decision and excerpt. Do not infer onset from the report page date. | `national_near_full_case_review.csv` |
| Regulated parent securities | 147 provisional owner rows across 127 events | Dated parent/subsidiary filings and transaction records covering each event; retain security identity, listing interval, and ownership chain. Adjacent EIA years agree for 142 rows but cannot prove event-hour ownership. | `provisional_ticker_continuity_queue.csv` |
| Indirect Green Mountain exposure | Two 2020 Millstone events retain unresolved ENB candidates | Trace the 2020 Noverco–Energir–Green Mountain ownership percentages and any economic or voting rights; distinguish the 1.73% direct plant share from ENB's indirect fraction. ENB's interest ended December 30, 2021. | `ticker_unresolved_queue.csv` |
| Historical price bars | Five EE and five EDF event/ticker pairs unavailable from the pinned Yahoo source | Obtain correctly identified, licensed historical El Paso Electric and EDF daily or intraday series. Today's `EE` is a different issuer. | `national_price_missing.csv` |
| Announcement-time market response | Daily close screen only | Verified first-public event time, intraday stock and benchmark quotes, bid/ask spread and transaction costs, concurrent issuer news, and an event-time control design. | `national_equity_daily_report.md` |

The [ticker audit](../../data/curated/national-reactors/ticker_audit_report.md),
[annual owner audit](../../data/curated/national-reactors/event_owner_annual_continuity_report.md),
[NRC clock audit](../../data/curated/national-reactors/publication_clock_report.md),
and [daily equity report](../../data/curated/national-reactors/national_equity_daily_report.md)
give the counts, evidence, and rebuild steps. Do not promote an unresolved
field to a timestamp or tradable ticker simply to fill a backtest row.
