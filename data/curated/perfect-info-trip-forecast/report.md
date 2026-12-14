# Trip-timing and estimated-size oracle forecast test

Fit on 2018–2022; evaluate on 2023. At a hypothetical 16:00 Eastern cutoff the day before delivery, compare the same linear calendar model with and without future information about reviewed, unplanned reactor trips. The oracle window covers the remaining fraction of the onset hour and six subsequent full hours. One version knows onset only; the other also uses estimated lost GW from EIA annual capacity times pre-trip power percentage. Actual recovery time is unavailable. Targets are PJM RTO real-time LMP and RT minus DA spread, in USD/MWh. Archived DA is a separate sensitivity because its historical posting time/version is unverified.

| Inputs | Training | Oracle | Target | 2023 events | All-hour MAE change | Trip-hour baseline MAE | Trip-hour oracle MAE | Trip-hour MAE change | Trip-hour 95% CI | Oracle coefficient |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| calendar only | all years | trip onset | RT LMP | 6 | -0.045 | 15.282 | 89.265 | -73.983 | [-78.80, -68.15] | +85.93 |
| calendar only | all years | trip onset | RT−DA spread | 6 | -0.160 | 8.557 | 63.727 | -55.170 | [-62.24, -45.39] | +70.91 |
| calendar only | all years | estimated GW | RT LMP | 6 | -0.042 | 15.282 | 91.711 | -76.429 | [-91.17, -60.57] | +85.06 |
| calendar only | all years | estimated GW | RT−DA spread | 6 | -0.169 | 8.557 | 66.720 | -58.163 | [-71.88, -42.43] | +70.60 |
| calendar only | without Elliott | trip onset | RT LMP | 6 | -0.002 | 15.458 | 23.025 | -7.568 | [-8.72, -6.20] | +9.78 |
| calendar only | without Elliott | trip onset | RT−DA spread | 6 | +0.000 | 8.684 | 8.907 | -0.223 | [-0.64, +0.27] | +0.98 |
| calendar only | without Elliott | estimated GW | RT LMP | 6 | -0.001 | 15.458 | 22.157 | -6.700 | [-8.42, -4.97] | +8.20 |
| calendar only | without Elliott | estimated GW | RT−DA spread | 6 | -0.000 | 8.684 | 8.683 | +0.001 | [-0.00, +0.00] | -0.00 |
| calendar + archived DA | all years | trip onset | RT LMP | 6 | -0.208 | 8.818 | 60.983 | -52.166 | [-59.56, -42.37] | +69.17 |
| calendar + archived DA | all years | trip onset | RT−DA spread | 6 | -0.208 | 8.818 | 60.983 | -52.166 | [-59.56, -42.37] | +69.17 |
| calendar + archived DA | all years | estimated GW | RT LMP | 6 | -0.221 | 8.818 | 63.996 | -55.178 | [-68.82, -39.92] | +68.93 |
| calendar + archived DA | all years | estimated GW | RT−DA spread | 6 | -0.221 | 8.818 | 63.996 | -55.178 | [-68.82, -39.92] | +68.93 |
| calendar + archived DA | without Elliott | trip onset | RT LMP | 6 | +0.000 | 8.702 | 8.974 | -0.272 | [-0.75, +0.28] | +1.11 |
| calendar + archived DA | without Elliott | trip onset | RT−DA spread | 6 | +0.000 | 8.702 | 8.974 | -0.272 | [-0.75, +0.28] | +1.11 |
| calendar + archived DA | without Elliott | estimated GW | RT LMP | 6 | +0.000 | 8.702 | 8.722 | -0.020 | [-0.08, +0.05] | +0.11 |
| calendar + archived DA | without Elliott | estimated GW | RT−DA spread | 6 | +0.000 | 8.702 | 8.722 | -0.020 | [-0.08, +0.05] | +0.11 |

Positive MAE change means the oracle forecast was more accurate. The CI resamples events, not individual hours. Each trip gets equal weight in that interval. The onset coefficient is USD/MWh per full trip hour; the size coefficient is USD/MWh per estimated lost GW. These are training associations, not causal price impacts.

## Finding

With the Elliott storm day in training, perfect trip timing worsens 2023 trip-hour spread MAE by $55.17/MWh. Removing that storm day reduces the learned trip coefficient to +0.98 USD/MWh. On the 42 2023 trip and post-trip hours, baseline spread MAE is $8.68/MWh and onset-oracle MAE is $8.91/MWh, an improvement of -0.22 USD/MWh. The estimated-GW oracle changes trip-hour MAE by +0.001 USD/MWh, with a 95% event bootstrap interval of [-0.002, +0.003]. Neither oracle shows reliable incremental spread forecast value on the 2023 events in this simple model.

## Limits

The reviewed ledger contains exact trip onset, while lost MW is estimated from annual capacity and pre-trip power percentage. It does not contain hourly output or recovery time, so this is not a full perfect derating-MW test. The primary calendar-only input set avoids relying on unverified historical publication times. The archived-DA sensitivity uses a retrospective price vintage; the 2023 DA posting audit has not established its point-in-time availability at the stated cutoff. Historical NRC notification time also differs from public posting time. The 2023 events have already been studied elsewhere in the project, so this is an evaluation slice rather than a pristine holdout. No weather forecast archive is included; the result cannot attribute price changes causally to the trip.

Reproduce with `python -m research.perfect_info_trip_forecast` from the project root. Event-hour forecasts are in `event_hour_predictions.csv` and exact results/input hashes in `results.json`.
