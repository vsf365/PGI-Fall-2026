# Exploratory equity-price source QC

The pinned `data/raw/equity-prices/manifest.json` describes a Yahoo Finance download through yfinance 0.2.66 on 2026-12-14 UTC. Its `yfinance_daily.csv` contains `Close`, `Adj Close`, volume, dividends, and stock-split fields. These are **outcome prices retrieved later**, not a price vintage known at each 2018–2023 outage. Preserve the manifest hash and retrieval timestamp with every event-study result.

## Coverage and event checks

| Historical security | Query symbol | Daily bars | First bar | Last bar | Missing adjusted prices |
| --- | --- | ---: | --- | --- | ---: |
| EXC, PEG, BRK.B, AEP, D, SPY, XLU | Same, except BRK-B for BRK.B | 1,530 each | 2018-01-02 | 2024-01-31 | 0 |
| CEG | CEG | 501 | 2022-02-02 | 2024-01-31 | 0 |
| TLNE | successor TLN | 153 | 2023-06-23 | 2024-01-31 | 0 |

Every symbol has a bar on every SPY trading date in its active period. There are no duplicate symbol/date rows or nonpositive adjusted closes. The TLNE series has one zero-volume bar, **2023-09-18**, outside the mapped **2023-11-10** Susquehanna event window.

The November 2023 TLNE prices are independently corroborated by [ChartExchange's historical OTC TLNE table](https://chartexchange.com/symbol/otc-tlne/historical/): Nov. 9 close **$53.77**, Nov. 10 **$54.75**, and Nov. 13 **$55.42**, matching the yfinance snapshot. Nov. 10 volume is **66,271** on that source versus **66,300** in Yahoo, so Yahoo volume appears rounded and should not be used as an exact share count. The snapshot's fourth-quarter 2023 TLNE closing-price range, **$51.75–$64.00**, also matches [Talen's later SEC price-range disclosure](https://ir.talenenergy.com/static-files/e898a01f-238b-45ac-9a9a-c7869da6f071#page=50). [Talen's June 23, 2023 release](https://ir.talenenergy.com/news-releases/news-release-details/talen-energy-corporation-announces-listing-otc-pink-market) confirms the historical `TLNE` symbol began OTC trading that day; this collector explicitly queries its later `TLN` symbol and floors the series at that date.

## EXC separation and adjustments

Yahoo's `stock_splits` field records **1.402** for EXC on **2022-02-02**. That is the [Exelon–Constellation separation](https://investors.constellationenergy.com/news-releases/news-release-details/constellation-launches-largest-us-clean-energy-company-after), when CEG began regular-way trading. Treat the Yahoo entry as a vendor corporate-action adjustment, not as evidence of a conventional EXC stock split. Yahoo's pre-separation `Close` and `Adj Close` are retrospectively adjusted. **Do not chain an EXC return across the separation into CEG or interpret the EXC price discontinuity as a reactor event return.** None of the 40 mapped trip events is within a few trading days of the Feb. 1–2 separation, so ordinary short event windows should avoid it, but the study should enforce that explicitly.

## Safeguards for the event study

1. Join prices by the dated `security_id` and historical ticker mapping, then require all event-window bars and SPY/XLU benchmark bars. Never forward-fill a missing security bar. Flag zero-volume or stale OTC bars.
2. Calculate returns from `Adj Close` **within one security's history**; retain `Close`, dividends, split field, and source hash for audit. Exclude any window that spans a spin-off, initial listing, or other major corporate action until its total-return treatment is verified.
3. Pin each download as an immutable snapshot. The current collector overwrites the same CSV and manifest on rerun, and Yahoo adjustments can change after later actions. Record the snapshot hash used for each result.
4. Keep TLNE as a separately flagged OTC sensitivity. The Nov. 10 close is corroborated, but the queried `TLN` successor history is vendor-mapped and OTC liquidity is limited. Verify exact dates and any final result against an independent licensed or contemporaneous historical price source.
5. Compare abnormal returns against both SPY and XLU. XLU is a useful utility-sector control, but it is not an independent no-exposure control for utility stocks. Daily closes also cannot isolate the reaction to an intraday NRC notice; anchor each event to the first public outage time and the correct market session before interpreting a return.
