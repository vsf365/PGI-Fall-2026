# National equity response screen

This is a **retrospective daily-price screen**, not a trading backtest. The
260 NRC scram candidates are labeled by the date of the physical event. The
market may have been closed then, the unit may have been below full power,
and the event may have been planned. An NRC receipt time is not proof that
the information was public. See `publication_clock_audit.csv` and
`national_scram_notice_review.csv` for separate timing and event evidence.
The publication audit verified receipt for all 260 candidates but historical
first-public posting for **none** of them.

## Method

`collect_national_prices.py` downloads daily adjusted closes for researched
owner tickers plus SPY and XLU through Yahoo Finance/yfinance. Its ignored raw
snapshot has a SHA-256 hash in the tracked
`data/manifests/national_equity_prices.json` and local raw manifest;
`national_price_coverage.json` lists symbol coverage. Adjusted closes are the
download vintage, not what a trader saw in 2018–2023. The historical EE of El
Paso Electric is deliberately unavailable: the currently downloadable EE is
a different company. The [SEC-documented 2024 PNM-to-TXNM symbol change](https://www.sec.gov/Archives/edgar/data/1108426/000110842624000082/txnm08052024ex991.htm) lets
Yahoo's TXNM history supply the 2018–2023 PNM bars under the historical PNM
label. Delisted EDF history remains unavailable from this source.

`study_national_equities.py` uses `scram_event_ticker_links.csv` and keeps
supported links separately from provisional ones. For each event/ticker it
finds the first U.S. stock session on or after the physical event **date**.
“Aligned” is the prior adjusted close to that session's close; “next” is that
close to the following session's close. The result subtracts SPY or XLU's
return over the same sessions. Multiple tickers on one event are averaged
first; event means receive equal weight. A 20,000-draw event bootstrap gives
descriptive intervals. Neither the matched session nor close is a valid trade
entry without a first-public timestamp. In particular, when an event happens
after the market closes, the aligned return precedes the event.

As a timing sensitivity, the study also measures the first **complete** U.S.
stock session after the verified NRC receipt time. If receipt was at or after
9:30 a.m. Eastern on a stock session, that complete session is the next one.
This avoids calling a close before receipt an after-receipt outcome; it is
still **not** a tradable entry, because receipt is not verified publication.
The physical-date-aligned and receipt-first-full sessions differ for 140 of
252 priced event/ticker pairs, so the clock choice materially changes which
daily return is measured.

## Result

There are 262 mapped event/ticker candidate pairs, of which 252 have this
source's required stock and benchmark bars. These represent 216 distinct
candidate events and include 22 priced tickers. Ten pairs lack bars: five
historical EE and five EDF. Another 44 candidate events have no
listed ticker candidate in the ownership map.
The 2023 Millstone event no longer includes ENB after the documented 2021
Noverco sale; this removes one stale event/ticker pair from the earlier screen.

| Mapping subset | Events with prices | Mean aligned stock minus SPY, percentage points | Mean next stock minus SPY, percentage points |
| --- | ---: | ---: | ---: |
| Dated ticker link only | 89 | −0.005 (95% bootstrap −0.335 to 0.320) | 0.086 (−0.179 to 0.353) |
| Dated ticker link, outside PJM | 56 | 0.216 (−0.231 to 0.643) | −0.047 (−0.421 to 0.326) |
| Dated or provisional ticker link | 216 | 0.084 (−0.121 to 0.284) | 0.077 (−0.101 to 0.253) |

The NRC notice review matched all 260 event numbers to official reports;
219 inherited report URL dates were wrong. It conservatively identifies 40
previously reviewed near-full, unplanned PJM trips, 125 additional near-full
scrams requiring plannedness review, 63 below-90%-initial-power candidates,
and smaller planned, retracted, or ambiguous groups. The 40 reviewed trips
produce 29 priced events when all their supported and provisional links are
included: mean aligned stock minus SPY **−0.163** percentage points (95%
bootstrap −0.666 to 0.299), and mean next-session stock minus SPY **0.225**
(−0.138 to 0.600). The 125 additional near-full review candidates produce
107 priced events; their corresponding means are 0.171 (−0.116 to 0.454)
and 0.039 (−0.226 to 0.310). These are separate groups, and the latter
events must not be described as confirmed unplanned trips.

A further [near-full notice text screen](national_near_full_case_review.csv)
finds 100 of the 125 with an affirmative trip and possible cause phrase;
this is a **heuristic source-text candidate**, not a manually confirmed
unplanned outage. It also catches one explicit NRC retraction that the old
ledger missed. Eighty-five of these 100 have priced ticker candidates. Their
event-date-aligned stock minus SPY mean is 0.176 percentage points (95%
bootstrap −0.124 to 0.467), their next-session mean is 0.011 (−0.277 to
0.298), and their first complete session after receipt averages 0.034
(−0.277 to 0.333). Each interval spans zero, and these rows still need
event-date ticker, plannedness, physical-onset, and publication review.

On the receipt-clock sensitivity, the 29 reviewed trips have mean first-full-
session stock minus SPY **0.266** percentage points (95% bootstrap −0.146 to
0.655); the 107 near-full review candidates have **0.097** (−0.173 to 0.364).
The intervals again span zero. This compares daily sessions after agency
receipt, not prices at the instant the public learned about an event.

The strictly mapped candidate averages are small and the intervals span
zero. This **does not establish an absence of tradable alpha**: the national
events are mostly unreviewed, the date window can precede the event, and
daily closes cannot isolate a reaction just after disclosure. It equally
does not establish an effect attributable to the outage. Weather, demand,
regional power prices, and other company news can affect the same return.
Ticker links labeled provisional must not be promoted by these results.

The row-level returns, missing pairs, coverage, and exact summary are in
`national_issuer_daily_returns.csv`, `national_price_missing.csv`,
`national_price_coverage.json`, and `national_equity_daily_summary.json`.
The original 40-event PJM study uses a different, reviewed sample and
notification-aligned design, so its estimates are not directly comparable.

## Rebuild

From the repository root, with project dependencies installed:

```powershell
python -m research.national_reactors.collect_national_prices
python -m research.national_reactors.study_national_equities
```

The first command requires network access and can change as Yahoo revises
history or availability. The second reads the pinned local snapshot and
checks its hash. A credible announcement-time test also needs verified first
public disclosure times, event-date securities and ownership, a reviewed
unplanned-event sample, and intraday quotes with spread and company-news
controls. Those fields are not supplied by daily status, annual EIA ownership,
or an NRC receipt timestamp.
