# NRC timing, the 40-trip sample, and the XLU comparison

## What “Notification Time” means

The NRC's [Event Notification System glossary](https://www.nrc.gov/education-regulatory-research/glossary/event-notification-system)
calls it an **internal** system for tracking *incoming* notifications. The
[NRC's reactor event dataset description](https://www.nrc.gov/documents-reports/nrc-data)
describes the event report field as **how and when the NRC was notified**.
In a [2019 NRC request for comment reproduced in PSEG's filed response](https://downloads.regulations.gov/NRC-2018-0201-0009/attachment_1.pdf#page=5),
the NRC separately says it publishes received event notifications on its
website every weekday. These are two steps: the licensee informs the NRC,
then the NRC publishes a public report. The notice's `Notification Time` is
the first step. The sources do **not** say that the second step happened at
that same minute.

For [Braidwood EN 53443](https://www.nrc.gov/reading-rm/doc-collections/event-status/event/2018/20180604en#en53443),
14:00 ET on June 4, 2018 is the NRC notification time; the event was at
09:20 CDT. We have not found the webpage's first-public timestamp. The 40
pinned notices provide no such timestamp. Their saved page dates are not a
substitute: 17 legacy ledger URL dates disagree with the audited page dates,
and three audited report dates precede the NRC notification date. Archived
pages can contain later revisions. Another outlet could have reported a trip
earlier; we have not established the earliest public source either.

## Why this study has 40 trips

The [reviewed trip ledger](../../../research/reviewed_trips.json) is a
**2018-2023 PJM, near-full-power, unplanned scram subset**, originally built
for the PJM electricity-price experiment. The source is the NRC operating
reactor **scram** dataset, which does not cover every partial derating or
outage. The project's hourly PJM and weather files contain far more rows
because they are time series, not one row per trip.

| Ledger step | Candidates remaining | Excluded at this step |
| --- | ---: | ---: |
| NRC scram candidates reviewed for 2018-2023 | 260 | — |
| Within PJM | 67 | 193 outside PJM |
| Eligible for this study | **40** | 18 below/unknown 90% initial power, 5 NRC retractions, 1 planned, 3 ambiguous |
| With mapped public stock | **29** | 11 with no defensible direct listed security |

The 193 outside-PJM candidates were screened out before a full equity review;
they are **not** 193 confirmed unplanned full-power outages. PJM geography
was necessary for the original PJM price study, but is not intrinsically
necessary for an equity-price study. The current 40 are a selected sample of
20 reactor dockets, not a census of nuclear outages.

## What produces the XLU number

The calculation gives each outage equal weight after averaging its mapped
public owners, and excludes Berkshire Hathaway's diluted ownership link.
On the first complete trading session after NRC receipt, mean adjusted-close
returns were:

| Series | Mean one-session return |
| --- | ---: |
| Mapped stock basket | +0.405% |
| SPY | +0.203% |
| XLU | +0.028% |
| Stock minus SPY | +0.202 percentage points |
| Stock minus XLU | **+0.377 percentage points** |

Thus about 0.175 points of the apparent XLU-relative advantage is the
**SPY-minus-XLU difference** on those dates. The rest is the stock's
SPY-relative return. XLU is also not an independent utility control. Its
[2019 SEC portfolio filing](https://www.sec.gov/Archives/edgar/data/1064641/000119312519307136/d818899dncsr.htm)
shows EXC at 5.3% of fund assets; its
[September 2023 filing](https://www.sec.gov/Archives/edgar/data/1064641/000119312523289829/d655772dncsr.htm)
includes CEG, EXC, PEG, AEP, and D. Exact event-date holdings were not
reconstructed. The overlap complicates the comparison, though it does not
by itself explain a positive owner-minus-XLU return.

### Robustness and timing

- The 29-outage XLU-relative mean is +0.377 points; a simple event bootstrap
  gives a 95% interval of **[+0.128, +0.626]**. Removing any one outage leaves
  a mean of **+0.325 to +0.433**, and 21 of 29 event means are positive. The
  result is not caused by a single row.
- Five after-close notices have a mean of **+1.091** points and contribute
  about half the overall mean. The remaining 24 have **+0.228** points, with
  bootstrap interval **[-0.016, +0.465]**. After-close events are especially
  vulnerable to intervening news and uncertainty about public release time.
- An XLU-beta model fitted only on 55-120 prior trading sessions, excluding
  nearby outage dates, leaves **+0.361** points of mean event residual.
  Adding SPY and XLU as factors leaves **+0.288** points. Simple beta mismatch
  does not erase the descriptive association.
- Same-ticker, same-quarter ordinary-day sampling yields a two-sided
  randomization p value of **0.139** for stock-minus-XLU. Adding weekday
  matching yields **0.013**. The weekday-matched pool is small (minimum four,
  median eight available days per outage). The factor-model comparisons are
  similarly sensitive to matching: the two-factor residual has p **0.115**
  without weekday matching and **0.010** with it. These were exploratory
  checks among several windows and benchmarks, not a pre-registered test.
- The issuer mix is uneven: EXC has 15 observations and mean +0.229 points
  versus XLU; CEG has eight and mean +0.704. In Peach Bottom event `2022:12`,
  CEG beat XLU by **3.791** points on May 17, 2022, while co-owner PEG lagged
  XLU by **0.166** points. That divergence is consistent with important
  company-specific movement besides the common reactor trip.

The largest positive event contribution is CEG on November 8, 2023, the
session after the Calvert Cliffs 2 trip. CEG beat XLU by **1.828** points.
Constellation had reported [earnings and raised guidance on November 6](https://www.sec.gov/Archives/edgar/data/1868275/000186827523000078/ceg-20231106991.htm),
and the NRC issued a [separate Constellation-related Zion site announcement on November 8](https://www.nrc.gov/cdn/doc-collection-news/2023/23-073.pdf).
Neither source proves what moved the stock; both show why a reactor-only
explanation would be unsafe.

## Interpretation

There is a **positive daily owner-versus-XLU association** in this selected
sample. It survives a simple beta adjustment and is not one outlier. It does
not establish that a trip benefited the owner: NRC public posting time is
unverified, daily bars cannot isolate the announcement, XLU overlaps the
owners, company news can move the same stocks, and the PJM-only sample omits
most NRC scram candidates. The stronger weekday-matched result makes this
worth testing on a larger, independently defined sample with a verified
public-information clock. It is not yet an executable strategy.

The exact breakdown and event ranking are in `xlu_diagnostics.json`,
`xlu_outage_ranking.csv`, and `xlu_event_diagnostics.csv`. Rebuild with
`python -m research.equity_event_study.diagnose_xlu` after the base study.
