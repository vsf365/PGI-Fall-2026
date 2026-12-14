# Hourly PJM price paths around reactor trips

For each measured trip common to the event-time and notification-time runs, this table compares hourly real-time LMP and RT–DA spread with the mean for the same local weekday/hour in available weeks 1–4 before and after. It excludes adjacent NRC candidate dates and requires at least two control weeks. Values are hourly anomalies in USD/MWh.

This is an exploratory timing analysis. It does not match on weather/load, establish a causal effect, or prove the notice was publicly visible at its NRC notification time.

## Development

| Anchor | Hour offset | Events | Mean RT anomaly | Mean RT–DA spread anomaly | Positive spread share |
| --- | ---: | ---: | ---: | ---: | ---: |
| event | -3 | 31 | +12.02 | +6.97 | 58% |
| event | -2 | 31 | +60.77 | +54.53 | 55% |
| event | -1 | 31 | +41.75 | +34.59 | 48% |
| event | +0 | 31 | +99.52 | +92.86 | 68% |
| event | +1 | 31 | +90.05 | +82.66 | 71% |
| event | +2 | 31 | +126.41 | +119.12 | 58% |
| event | +3 | 31 | +93.18 | +84.42 | 55% |
| event | +4 | 31 | +36.77 | +27.15 | 55% |
| event | +5 | 31 | +56.01 | +47.19 | 45% |
| event | +6 | 31 | +65.82 | +57.11 | 55% |
| event | +7 | 31 | +44.97 | +35.32 | 58% |
| event | +8 | 31 | +29.43 | +21.21 | 55% |
| notification | -3 | 31 | +86.14 | +80.63 | 58% |
| notification | -2 | 31 | +96.44 | +90.71 | 58% |
| notification | -1 | 31 | +116.45 | +109.74 | 68% |
| notification | +0 | 31 | +108.10 | +101.46 | 61% |
| notification | +1 | 31 | +40.76 | +33.36 | 55% |
| notification | +2 | 31 | +54.49 | +45.87 | 52% |
| notification | +3 | 31 | +68.08 | +57.83 | 48% |
| notification | +4 | 31 | +41.61 | +32.10 | 55% |
| notification | +5 | 31 | +33.27 | +24.41 | 68% |
| notification | +6 | 31 | +26.26 | +18.86 | 52% |
| notification | +7 | 31 | +10.01 | +2.61 | 48% |
| notification | +8 | 31 | +0.31 | -5.28 | 45% |

## Validation

| Anchor | Hour offset | Events | Mean RT anomaly | Mean RT–DA spread anomaly | Positive spread share |
| --- | ---: | ---: | ---: | ---: | ---: |
| event | -3 | 6 | +4.39 | +5.43 | 50% |
| event | -2 | 6 | +9.41 | +11.15 | 83% |
| event | -1 | 6 | +8.45 | +11.00 | 33% |
| event | +0 | 6 | +17.49 | +19.99 | 83% |
| event | +1 | 6 | +12.26 | +13.73 | 67% |
| event | +2 | 6 | -2.68 | +1.13 | 50% |
| event | +3 | 6 | -4.14 | +1.25 | 50% |
| event | +4 | 6 | -1.59 | -0.70 | 33% |
| event | +5 | 6 | -4.32 | -3.25 | 33% |
| event | +6 | 6 | -4.63 | -1.58 | 50% |
| event | +7 | 6 | -0.71 | -0.56 | 50% |
| event | +8 | 6 | +12.70 | +11.60 | 67% |
| notification | -3 | 6 | +15.95 | +18.02 | 83% |
| notification | -2 | 6 | +12.23 | +14.43 | 83% |
| notification | -1 | 6 | +10.42 | +12.31 | 50% |
| notification | +0 | 6 | -2.98 | +0.78 | 33% |
| notification | +1 | 6 | -2.97 | -1.36 | 33% |
| notification | +2 | 6 | -2.55 | -1.67 | 50% |
| notification | +3 | 6 | -4.06 | +0.09 | 33% |
| notification | +4 | 6 | -3.61 | +1.11 | 67% |
| notification | +5 | 6 | +0.57 | +3.42 | 67% |
| notification | +6 | 6 | +4.68 | +9.57 | 50% |
| notification | +7 | 6 | +15.76 | +26.56 | 83% |
| notification | +8 | 6 | +5.77 | +21.49 | 83% |
