# Can reactor trips signal a wider PJM power-price spread?

A candidate signal predicts that an unexpected reactor trip will widen the PJM RTO real-time minus day-ahead price spread over the next six full hours. The adjusted spread widened after **1 of 6** validation trips in 2023. The development average depends heavily on a single storm. These results give little support for using trip onset alone as a directional signal.

| Sample | Trips | Mean spread change | Median spread change | Mean real-time price change | Mean spread change, weather/load matched |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018–2022 | 31 | +29.25 | +2.67 | +33.29 | +29.28 |
| 2018–2022 excluding Dec 24, 2022 | 30 | +0.06 | +1.37 | +3.61 | +0.09 |
| 2023 | 6 | -3.42 | -2.05 | -3.17 | -4.10 |
| 2023, settled prices | 6 | -3.58 | -1.48 | -3.19 | -3.76 |

All changes are comparison-adjusted, in USD/MWh. On December 24, 2022 the adjusted spread widened by **$904.90/MWh**. PJM documented a maximum generation emergency that morning. This simultaneous grid stress complicates attribution to the trip. [PJM storm analysis, pp. 32 and 79](https://www.pjm.com/-/media/DotCom/library/reports-notices/special-reports/2023/20230717-winter-storm-elliott-event-analysis-and-recommendation-report.pdf)

**How the test works.** NRC event notices establish trip onset. For each qualifying trip, subtract the mean in the six complete hours before onset from the mean in the six complete hours after onset, skipping any partial hour. Subtract the average change at the same local hours and weekday up to four weeks either side. The last column uses the two comparison weeks closest in pre-trip temperature, dew point and load. [Methods and event estimates](reports/pjm_trip_response.md)

**What would qualify as a signal?** At the forecast cutoff, compare a baseline using calendar and available market data with the same model plus outage information. Measure the change in spread forecast error on unseen dates. The current study uses physical onset learned retrospectively and comparison weeks on both sides of each trip. It measures historical price response. Public notice availability, executable entry prices, costs and trading returns have yet to be tested. The 2024–2025 forecast test still needs verified day-ahead price posting times and versions. [Posting audit](reports/pjm_2023_posting_audit.md)

**Reproduce.** From the repository root, run `python3 research/trip_report.py` to regenerate this file or add `--check` to verify it. The script recalculates the table from the committed individual trip estimates. [Event data](reports/pjm_trip_response.json) · [Hourly source rebuild](README.md#reproduce-the-signal-study)
