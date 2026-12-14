# NRC-notification PJM DEC shadow backtest

## Rule

When an NRC notice confirms an unplanned reactor trip, buy a 1 MW day-ahead virtual DEC position for the first six complete delivery hours after notification. A DEC earns RT LMP minus DA LMP. Enter at the first full hour after the notification hour; exit after six hours. Use the event-time direction only as a pre-specified hypothesis: a lost generator may make real-time supply tighter than the day-ahead schedule.

## Critical execution limitation

This is a shadow test of the post-notification settlement spread, not a feasible same-day order. PJM virtual INC/DEC transactions are day-ahead-only. PJM's market timeline closes the day-ahead bid/offer window at 11:00 on the day before delivery; this signal arrives during the outage day. The tested entry therefore uses prices that a new same-day virtual position could not capture. A tradable version must target a later delivery day and establish that the unit is still offline before that day's bid cutoff.

## Results

P&L is for one 1 MW position, before credit charges and other market-specific costs. Cost rows subtract the assumed round-trip cost per MWh for six MWh. Control-adjusted P&L subtracts the same-hour average from nearby weeks 1–4 before and after, using the timing study's controls.

| Period | Assumed cost ($/MWh) | Trades | Mean net ($/trade per MW) | Median net | Win rate | Mean vs controls | % beating controls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| development | 0.00 | 29 | +232.29 | +3.08 | 59% | +239.35 | 59% |
| development | 0.50 | 29 | +229.29 | +0.08 | 52% | +239.35 | 59% |
| development | 1.00 | 29 | +226.29 | -2.92 | 41% | +239.35 | 59% |
| development | 2.00 | 29 | +220.29 | -8.92 | 34% | +239.35 | 59% |
| development | 5.00 | 29 | +202.29 | -26.92 | 21% | +239.35 | 59% |
| validation | 0.00 | 6 | -13.08 | -20.57 | 33% | +11.16 | 50% |
| validation | 0.50 | 6 | -16.08 | -23.57 | 33% | +11.16 | 50% |
| validation | 1.00 | 6 | -19.08 | -26.57 | 33% | +11.16 | 50% |
| validation | 2.00 | 6 | -25.08 | -32.57 | 33% | +11.16 | 50% |
| validation | 5.00 | 6 | -43.08 | -50.57 | 17% | +11.16 | 50% |

## Interpretation

The development period is for inspection; 2023 is the holdout-like validation slice. A few extreme intervals can dominate mean P&L, so the report includes medians and win rates. The validation sample contains only six events. It cannot establish a durable edge. The control comparison is descriptive and does not control fully for weather, load, concurrent outages, auction clearing, or bid selection.

This shadow strategy does not use the NRC notification as a public-availability timestamp, model whether a DEC would clear, or account for PJM participant registration, credit, uplift, or detailed transaction charges. It is not a recommendation to trade.

## Public references

- [FERC order describing PJM virtual DEC settlement](https://www.pjm.com/-/media/DotCom/documents/ferc/orders/2024/20240627-er17-1433-005.ashx): a DEC buys in day-ahead and sells in real-time, profiting when RT exceeds DA.
- [PJM Manual 11, market timeline](https://www.pjm.com/-/media/DotCom/documents/manuals/m11.ashx?la=en#page=21): the day-ahead bid/offer period closes at 11:00 the day before delivery.
- [Backtesting.py documentation](https://kernc.github.io/backtesting.py/doc/backtesting/index.html): public next-bar strategy/backtesting pattern; the trade ledger here is adapted to fixed-MWh PJM settlement rather than using an OHLC engine.

Reproduce from the project root with `python -m strat.backtest_notification_dec` after generating `data/curated/trip-response-timing/event_hour_detail.csv`.
