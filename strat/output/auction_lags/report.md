# NRC trip strategies at later PJM day-ahead auctions

## Design

Each signal is considered available one hour after NRC notification. The first simulated bid is the first PJM 11:00 Eastern day-ahead cutoff after that time; the first delivery is the following calendar day. Lags of 0–3 additional auctions and four fixed six-hour local delivery blocks are searched. One 1 MW INC or DEC position is assumed to clear in every targeted hour. Net P&L subtracts an assumed $2.00/MWh cost. Control-adjusted P&L compares the same hours with weeks 1–4 before and after, excluding nearby NRC candidate dates.

The six rule families are: all-event DEC (supply shock), all-event INC (spread fade), DEC when the notice follows onset within 2.5 hours, INC when notice delay is at least three hours, weekday DEC, and weekend INC. These filters use only information printed in the NRC notice. Each family chooses its best lag/block on 2018–2022 with at least eight trades; 2023 is then displayed for that same rule. The full 96-setting grid is in `grid.csv`.

## Development-selected settings and 2023 results

| Family | Direction | Extra auction days | Delivery hours ET | Dev trades | Dev mean net $/MW | 2023 trades | 2023 mean net $/MW | 2023 win rate |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| fast_notice_DEC | DEC | 2 | 12-17 | 12 | +14.05 | 2 | -55.21 | 0% |
| late_notice_INC | INC | 1 | 12-17 | 18 | +25.43 | 2 | -52.38 | 0% |
| spread_fade_INC | INC | 0 | 18-23 | 34 | +59.92 | 6 | -25.74 | 33% |
| supply_shock_DEC | DEC | 1 | 00-05 | 34 | -16.11 | 6 | -15.80 | 17% |
| weekday_DEC | DEC | 1 | 06-11 | 24 | -4.88 | 6 | -31.31 | 0% |
| weekend_INC | INC | 0 | 18-23 | 10 | +174.05 | 0 | n/a | n/a |

## Interpretation

Of 96 searched settings, 33 have positive mean net P&L in development. In 2023, 7 of 48 settings with at least three trades have positive mean net P&L. Selecting by 2023 performance would be data mining. The best 2023 mean is +110.10 $/MW across 6 trades, but its median is -1.18 $/MW; the largest single trade is +651.57 $/MW.

None of the development-selected settings with 2023 trades has positive mean net P&L in 2023. The weekend INC family has no 2023 notification events, so it cannot be assessed there.

These are auction-timing-feasible settlement proxies, not simulated filled PJM orders. The historical files do not establish when the NRC page became public, whether the unit was still out at the bid cutoff, whether PJM-RTO node 1 is eligible for this virtual bid, whether a chosen offer would clear, or actual transaction charges and credit use. The real-time and day-ahead prices are retrospective outcomes. The 2023 sample was examined earlier in this project, so this search does not create a clean untouched holdout. Scanning 96 settings raises false-discovery risk; an isolated positive setting is not evidence of alpha.

## Sources

- [PJM Manual 11](https://www.pjm.com/-/media/DotCom/documents/manuals/m11.ashx?la=en#page=21): the day-ahead bid/offer period closes at 11:00 Eastern on the day before delivery.
- [FERC PJM virtual transaction order](https://www.pjm.com/-/media/DotCom/documents/ferc/orders/2024/20240627-er17-1433-005.ashx): INC sells DA and buys RT; DEC buys DA and sells RT.
- [Backtesting.py documentation](https://kernc.github.io/backtesting.py/doc/backtesting/index.html): public event-driven entry/exit structure adapted here to fixed-hour PJM settlement accounting.

Reproduce with `python -m strat.search_auction_lags` from the project root.
