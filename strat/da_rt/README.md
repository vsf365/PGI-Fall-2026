# PJM day ahead versus real time spread study

This is a non-event strategy test. Each morning before the 11:00 Eastern day-ahead bid deadline, it forecasts the next delivery day's hourly difference between real-time and day-ahead LMP at the PJM-RTO aggregate. A positive forecast calls for a DEC (buy DA, sell RT); a negative forecast calls for an INC (sell DA, buy RT). The study groups delivery hours into four fixed six-hour blocks, with 1 MW per hour if a block is selected. The result is a **settlement proxy**, not actual cleared orders or a return on capital.

## Data and timing

- Source: the repo's pinned PJM hourly DA and RT Data Miner snapshots in `data/raw/trip-response/{development,validation}`. The normalized `data/curated/pilot/*-backfill-final/panel.csv` files cover 2018 through 2023. The code reads their archived DA and RT outcomes; it excludes conflicting hours and incomplete six-hour blocks, including DST blocks.
- Decision time: nominally 10:00 Eastern on D-1 for delivery date D. The day-ahead auction bid gate closes at 11:00 Eastern. **The price for D is not available at this gate.** Every feature is a DA–RT spread observed on D-4 or earlier. This gives at least three calendar days for the RT outcome to become available. Do not substitute D's eventual DA price as a feature.
- The source files are archived snapshots, not a vintage history of what a trader saw at each bid time. The four-day gap addresses ordinary reporting delay but cannot prove that historical corrections to old prices were absent. No weather or metered load from delivery day is used as a predictor.
- The archive price spread is the primary outcome. The 2023 settled DA/RT series is a separate sensitivity check; it is retrospective too.

## Fixed candidate rules

| Rule | Forecast / action |
| --- | --- |
| `always_inc` | INC every block |
| `always_dec` | DEC every block |
| `rolling_28` | Median of the same block's spreads over the 28 delivery days ending D-4 |
| `weekday_4` | Median of the same block on D-7, D-14, D-21, D-28 |
| `reversal_4` | Negative of the same block's D-4 spread |
| `blend` | Mean of `rolling_28` and `weekday_4` forecasts |

For the four conditional rules, trade DEC when the forecast exceeds +$4/MWh and INC when it is below −$4/MWh; otherwise skip. The threshold is fixed in code. A cleared trade is assumed to earn `position × (RT − DA) × 6 MWh`, less an assumed $2/MWh all-in charge. Both the crossing of a submitted INC/DEC price and actual charges are unknown. The study selects the rule with the highest mean net daily P&L in 2018–2022 and evaluates that fixed choice in 2023. This is a small rule comparison, but 2023 was previously examined elsewhere in this project, so it is not a pristine holdout.

## Results

| Rule | 2018–2022 mean $/MW/day | 2023 mean $/MW/day |
| --- | ---: | ---: |
| Always INC | −40.76 | +0.26 |
| Always DEC | −55.24 | −96.26 |
| 28-day median **(selected)** | **−3.39** | **−1.54** |
| Four previous weekdays | −14.32 | −11.64 |
| Four-day reversal | −10.17 | −32.31 |
| Median/weekday blend | −7.07 | −5.87 |

On 362 complete 2023 days, the selected rule totals **−$557 per 1 MW**. It takes 301 INC blocks, zero DEC blocks, and skips the other blocks. The development-selected unconditional baseline is always INC; its 2023 mean is +$0.26/MW/day. Selected-minus-baseline is −$1.80/MW/day, with a 7-day HAC 95% confidence interval of [−$23.18, +$19.59] and two-sided p = 0.869. A no-trade baseline is $0. This sample does not establish alpha.

The selected rule's fee sensitivity in 2023, as mean $/MW/day: $0/MWh fee: +$8.41; $1: +$3.43; **$2: −$1.54**; $5: −$16.46; $10: −$41.32. With the top 10% of its 2023 days by P&L removed (37 days), the remaining mean is −$15.08/MW/day. Using the later settled-price series gives −$11.21/MW/day on 363 complete days. Excluding 2022 from development selection still picks `rolling_28`; its 2023 outcome is unchanged. The fee-free profit is not a viable finding by itself, given unmodeled actual charges and fill uncertainty.

**Interpretation:** the approach can be scored with the existing data, but this test does not justify trading it. To make it executable, obtain a timestamped vintage of historical DA/RT feeds, verify the chosen bid location's eligibility and actual auction clearing, and replace the assumed charge with realized settlement charges. A fresh later period is needed after fixing any revised rule.

## Reproduce

From the repository root:

```powershell
python -m strat.da_rt.study
python -m strat.da_rt.test_study
```

Outputs: `output/summary.json` has every rule and damage check; `output/block_trades.csv` has block forecasts, positions, outcomes, and P&L. The two checks verify the feature clock and INC/DEC payoff signs.

## Market references

- [PJM Manual 11, day-ahead timetable](https://www.pjm.com/-/media/DotCom/documents/manuals/m11.ashx): 11:00 Eastern bid deadline and later DA results.
- [PJM Data Miner DA feed definition](https://dataminer2.pjm.com/feed/da_hrl_lmps/definition): daily posting after the auction.
- [PJM virtual transactions explanation](https://www.pjm.com/pjmfiles/directory/etariff/FercDockets/2361/20171017-er18-86-000.pdf): INC/DEC settlement directions and uplift exposure.
- [PJM Markets Gateway guide](https://www.pjm.com/-/media/DotCom/etools/markets-gateway/markets-gateway-user-guide.pdf): eligible INC/DEC bid locations and submission mechanics.
