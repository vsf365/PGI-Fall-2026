# PJM prices around unplanned reactor trips, 2018–2023

Across six reviewed trips in 2023, the PJM RTO real-time minus day-ahead price spread fell by an average of **$3.42/MWh** relative to nearby comparison weeks. Five of six adjusted changes were negative. The earlier average increase depends almost entirely on one trip during Winter Storm Elliott.

| Sample | Trips | Mean adjusted spread change | Median adjusted spread change | Mean adjusted real-time price change |
| --- | ---: | ---: | ---: | ---: |
| 2018–2022, hourly archive | 31 | +29.25 | +2.67 | +33.29 |
| 2018–2022, excluding Dec 24, 2022 | 30 | +0.06 | +1.37 | +3.61 |
| 2023, hourly archive | 6 | −3.42 | −2.05 | −3.17 |
| 2023, settlements-verified prices | 6 | −3.58 | −1.48 | −3.19 |

All values are USD/MWh. The December 24 trip had an adjusted spread increase of $904.90/MWh. PJM reported a maximum generation emergency that morning and widespread shortage pricing. The price change cannot be attributed to the reactor trip alone. [PJM storm analysis, pp. 32 and 79](https://www.pjm.com/-/media/DotCom/library/reports-notices/special-reports/2023/20230717-winter-storm-elliott-event-analysis-and-recommendation-report.pdf)

**Method.** For each trip, subtract the mean price in the six full hours before onset from the mean in the six full hours after onset. Subtract the average change for the same weekday and local hours one to four weeks either side, within the same sample. Give each trip equal weight. Drop incomplete or conflicting price windows and require at least two comparison windows. Exclude comparison dates within one day of a relevant NRC candidate. Three of 34 qualified development trips fell near another excluded candidate. All six validation trips qualified for comparison.

**Weather and load check.** Restricting each trip to the two comparison weeks closest on pre-trip conditions gave a 2023 mean spread change of **−$4.10/MWh** (−$3.76/MWh using settled prices). The 2018–2022 mean was +$29.28/MWh, or +$0.09/MWh excluding December 24. This exploratory check ranks weeks by Euclidean distance using six-hour mean temperature, dew point and load, scaled by 5°C, 5°C and 10,000 MW.

Concurrent grid disruptions and rapid changes in demand could still explain the differences. Comparison windows can recur across trips. Six validation trips provide limited evidence about the population response. Historical day-ahead prices lack verified posting times, so forecast improvement remains unmeasured and the 2024–2025 holdout remains sealed. [Posting evidence audit](pjm_2023_posting_audit.md)

**Reproduce** from the repository root with the pinned pilot builds. The output records the input checksums, exclusions, individual changes and comparison-week offsets. [Event-level results](pjm_trip_response.json)

```sh
python research/pjm_trip_response.py \
  --development data/curated/pilot/development-backfill-final \
  --validation data/curated/pilot/validation-backfill-final
```
