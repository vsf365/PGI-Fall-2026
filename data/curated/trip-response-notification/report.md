# Can reactor trips signal a wider PJM power-price spread?

**A reactor trip alone is a poor signal for a wider PJM spread.** An unexpected loss of generation could push real-time prices above what the day-ahead market anticipated. In the six full hours after a trip, however, the real-time minus day-ahead spread widened relative to comparison weeks for just 16 of 32 development trips and **2 of 6** validation trips.

The 2018–2022 mean fell from $-29.51/MWh to $-1.92/MWh when the Winter Storm Elliott trip was excluded. That episode raises a narrower question about trips during grid emergencies, but the storm and trip effects are hard to disentangle.

The 2023 mean stayed negative with settled prices, with weather and load matching, and after excluding the largest decline (-1.99 USD/MWh). Six trips are too few to justify reversing the rule. A narrowing signal would need an independent test.

| Sample | Trips | Mean spread change | Median spread change | Mean real-time price change | Mean spread change, weather/load matched |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018–2022 | 32 | -29.51 | +0.39 | -27.29 | -30.95 |
| 2018–2022 excluding Dec 24, 2022 | 31 | -1.92 | +0.78 | +0.56 | -3.35 |
| 2023 | 6 | -7.52 | -2.39 | -6.62 | -9.79 |
| 2023, settled prices | 6 | -6.86 | -1.90 | -6.66 | -8.50 |

All changes are comparison-adjusted, in USD/MWh. On December 24, 2022 the adjusted spread widened by **$-885.05/MWh**. PJM documented a maximum generation emergency that morning. This simultaneous grid stress complicates attribution to the trip. [PJM storm analysis, pp. 32 and 79](https://www.pjm.com/-/media/DotCom/library/reports-notices/special-reports/2023/20230717-winter-storm-elliott-event-analysis-and-recommendation-report.pdf)

**How the test works.** Event windows are anchored to the NRC **notification time** selected in `configs/pjm_pilot.toml`. For each qualifying trip, subtract the mean in the six complete hours before that timestamp from the mean in the six complete hours after it, skipping any partial hour. Subtract the average change at the same local hours and weekday up to four weeks either side. The last column uses the two comparison weeks closest in pre-window temperature, dew point and load. Notification-time mode requires a reviewed notification timestamp for every included event; it does not substitute event time when notification time is missing. [Methods and event estimates](reports/pjm_trip_response.md)

**What would qualify as a signal?** At the forecast cutoff, compare a baseline using calendar and available market data with the same model plus outage information. Measure the change in spread forecast error on unseen dates. This study uses the selected NRC notification time retrospectively and comparison weeks on both sides of each trip. It measures historical price response. Public notice availability beyond the recorded notification time, executable entry prices, costs and trading returns have yet to be tested. The 2024–2025 forecast test still needs verified day-ahead price posting times and versions. [Posting audit](reports/pjm_2023_posting_audit.md)

**Reproduce.** From the repository root, run `python3 research/trip_report.py` to regenerate this file or add `--check` to verify it. The script recalculates the table from the committed individual trip estimates. [Event data](reports/pjm_trip_response.json) · [Hourly source rebuild](README.md#reproduce-the-signal-study)
