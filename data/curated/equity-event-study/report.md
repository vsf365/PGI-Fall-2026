# Exploratory reactor-trip equity study

## Question and answer

If a reactor unexpectedly trips, does the mapped owner's stock fall relative
to the broad market? In this small 2018-2023 sample, **there is no consistent
negative daily stock response**. This is a descriptive exercise, not a
tradable announcement backtest: none of the 40 archived NRC notices establishes
when its contents first became public.

## What was collected

1. The project's reviewed event universe contains **40 eligible reactor trips**
   at 20 NRC dockets. The dated ownership mapping identifies at least one
   publicly traded security for **29 trips**; the remaining 11 have no mapped
   public stock. The 29 events create **41 issuer-event observations** across
   EXC, CEG, PEG, BRK.B, AEP, D, and TLNE. Ownership does not measure how
   material one unit is to an issuer's earnings.
   This is the PJM near-full-power scram subset of **260** reviewed NRC
   candidates in 2018-2023: 193 were outside PJM and 27 failed other study
   filters. It is not a census of all reactor outages. See the
   [sample and XLU investigation](xlu_investigation.md).
2. The scripts audited the exact [NRC Event Notification Report](https://www.nrc.gov/documents-reports/document-collections/events-reports-associated-with/event-notification-reports)
   HTML pinned in this project's source manifests. They matched each event
   number and parsed the report's `Notification Date` and `Notification Time`.
   All 40 NRC receipt times parsed. The median delay from reviewed trip onset
   to NRC receipt is **2.98 hours** (range 1.25-3.98 hours). The public posting
   time and any earlier independently verified public release remain unknown
   for **all 40**. The NRC describes its notification system as tracking
   [incoming reports internally](https://www.nrc.gov/education-regulatory-research/glossary/event-notification-system),
   and its [data catalog](https://www.nrc.gov/documents-reports/nrc-data)
   calls this field when the **NRC** was notified. A 2019
   [NRC question](https://downloads.regulations.gov/NRC-2018-0201-0009/attachment_1.pdf#page=5)
   describes public website publication as a separate weekday process.
3. The audited NRC page's date differs from the older ledger URL's date for
   **17 events**. Three audited page dates precede the notification date, so
   even the audited page date cannot identify first publication. Some archived
   pages contain later revisions. We retain the actual source URL, source
   identifier or snapshot hash, and retrieval time in `notices.csv`.
4. `collect_prices.py` downloaded Yahoo Finance daily `Close`, `Adj Close`,
   volume, dividends, and corporate actions through `yfinance` 0.2.66 for the
   seven historical securities, SPY, and XLU. The covered dates are 2018-01-02
   through 2024-01-31, with CEG beginning 2022-02-02 and historical TLNE
   beginning 2023-06-23. We explicitly request `auto_adjust=False` and use
   `Adj Close` for returns. The price snapshot SHA-256 is
   `1862e5630d223d48128e6736be279a39f6a953aed4268cb7a5d1c7e15f8454e0`.
   These adjusted prices are the **December 2026 retrieval vintage**; they
   are outcome measurements, not evidence of what a trader saw in 2018-2023.

For example, [Braidwood Unit 1 event 53443](https://www.nrc.gov/reading-rm/doc-collections/event-status/event/2018/20180604en#en53443)
reports an onset of 09:20 CDT on June 4, 2018 and NRC notification at 14:00 ET,
3 hours 40 minutes later. This does not tell us when the page appeared publicly.
The mapped stock, EXC, fell 1.10% from the prior close to that day's close;
its return was 1.57 percentage points below SPY. That daily bar includes many
hours before 14:00 ET, so it cannot locate the reaction within the day.

## How returns were calculated

The analysis converts NRC receipt to New York time and aligns it to the stock
calendar inferred from SPY daily bars. A receipt before the ordinary 16:00 ET
close uses that session; a later or nontrading-day receipt uses the next session.
For the **first full session**, a preopen receipt uses that day, while an
intraday or postclose receipt uses the next trading day. The calculations are:

| Window | Daily adjusted-close return |
| --- | --- |
| Prior | Session before the aligned session, as a receipt-timing diagnostic |
| Aligned | Prior close to close of the receipt-aligned session |
| Next | Aligned session close to next session close |
| First full | Prior close to the first complete session after NRC receipt |

Each stock return is compared separately with SPY and XLU over the same dates.
An outage with two mapped stocks is averaged **within the event** before
pooling events; the 95% intervals bootstrap those event means (20,000 draws,
fixed seed). The price window must have every stock and benchmark bar; no
prices are forward-filled. The code disallows an EXC window crossing the
February 2022 Constellation separation.

The `Prior` window is **not always before the physical outage**. For three
mapped trips, onset occurs during that session; two remain in the primary
sample. It must not be interpreted as a clean pre-onset baseline.

## Results

Primary descriptive figures exclude Berkshire Hathaway because its reactor
ownership exposure is especially diluted. They retain 29 outages and 36
issuer-event observations. Values are **percentage points of stock return
minus SPY return**, averaged equally across outages.

| Window | Event-equal mean | 95% bootstrap interval |
| --- | ---: | ---: |
| Prior | -0.409 | [-0.964, +0.133] |
| Receipt-aligned | +0.105 | [-0.447, +0.590] |
| Next | -0.020 | [-0.701, +0.549] |
| First full | +0.202 | [-0.334, +0.671] |

After excluding three mapped outages with specifically identified weather,
system emergency, or planned-testing context, the first-full-session SPY
relative mean is **+0.164 points** across 26 outages, with a 95% bootstrap
interval of **[-0.406, +0.666]**. The other outages have not all been cleared
of confounders; 19 Exelon/Constellation site notices explicitly remain
`not_assessed` for that question.

The first-full-session mean relative to XLU is **+0.377 points** (bootstrap
interval [+0.128, +0.626]). In a same-ticker, same-quarter placebo that
avoids the five sessions around each trip, the XLU-relative null mean is
+0.057 and the two-sided randomization p value is **0.139**. Adding **weekday
matching** changes the null mean to -0.018 and p to **0.013**. This narrower
control has few candidate days per outage (minimum 4, median 8), but the
positive XLU-relative association also appears after excluding three flagged
events (p **0.011** with weekday matching). The contrast between the two
placebos is a material sensitivity, not a settled finding. XLU is an imperfect
control for utility and generation companies, and these exploratory
comparisons span multiple windows and benchmarks.

For SPY, the first-full-session mean is +0.202, against a same-quarter null
mean of +0.096 (p **0.683**) or a quarter-and-weekday null mean of +0.147
(p **0.797**). There is no clear SPY-relative effect in these daily data.
These placebo calculations are diagnostics, not causal estimates or trading
tests.

The [XLU investigation](xlu_investigation.md) decomposes the +0.377-point
figure, checks event concentration and pre-event factor betas, and identifies
historical owner-stock overlap in XLU. The association survives those simple
checks; the publication clock and company-news confounding remain unresolved.

The first-full-session SPY-relative mean is **+0.429** for 15 EXC events and
**-0.257** for eight CEG events. These periods, companies, and event mixes
differ; this split is too small to infer a stable rule. TLNE and D each have
one event. The TLNE historical OTC closes around its November 2023 event were
cross-checked against an [independent OTC price table](https://chartexchange.com/symbol/otc-tlne/historical/),
but its data are queried through successor ticker TLN and should be treated
as a separate, thinly traded sensitivity.

## What this does and does not establish

- **26 of the 29 mapped trips** have onset and NRC receipt in the same equity
  trading session. Daily prices cannot distinguish a move at the outage from
  a move after NRC receipt. Intraday price data and an actual public information
  timestamp are needed for that question.
- NRC Notification Time is **agency receipt**, not verified public posting.
  Page dates, current page text, and our December 2026 retrieval timestamps
  cannot establish when the market first knew of an outage. The historical
  first-public clock remains the key missing input for a tradable strategy.
- Stock returns also reflect earnings, market factors, weather, electricity
  prices, other unit outages, and changing ownership exposure. The current
  data do not isolate the reactor trip's causal contribution.
- This study tests **equity prices**. It does not answer the separate
  perfect-information question about deratings and PJM spot-versus-forward
  electricity prices.

Next, obtain a timestamped historical public source (NRC feed/page capture,
company disclosure, or a unit-specific PJM message) for a narrow event subset,
then compare intraday stock returns before onset, between onset and publication,
and after publication. Save the original release version and source timestamp.
If those clocks cannot be verified, the daily result should stay descriptive.

## Reproduction and files

Run the commands in [`research/equity_event_study/README.md`](../../../research/equity_event_study/README.md).
See `notices.csv` for each reactor's NRC source, `issuer_event_returns.csv` for
each ticker and window, `summary.json` for exact statistics and snapshot hashes,
and `research/equity_event_study/price_qc.md` for price checks. The raw price
snapshot is under ignored `data/raw/equity-prices/snapshots/`.
