# PJM power prices as an equity signal

## Question

Can a publicly posted PJM day-ahead power-price surprise predict the next stock return of a company with PJM merchant-generation exposure? This is **equity trading only**: the strategy holds PEG or the utility-sector ETF XLU, never a power-market position. PEG is the primary full-period stock because the repo's reviewed equity map supports its PJM nuclear exposure from March 2018 onward and the pinned daily equity snapshot has adjusted opening prices. CEG, listed from February 2022, is a separate 2023 directional check. Neither company's share price has a mechanical one-for-one link to spot power: hedges, retail load, and non-PJM businesses matter.

## Clock and data

- The signal for delivery day D uses the mean PJM-RTO day-ahead LMP for D's 12:00–17:59 Eastern hours. PJM normally posts the day-ahead feed between noon and 1:30 p.m. on D-1. The hypothetical stock entry is **the opening price on D**. Weekend and holiday deliveries produce no trade when the stock exchange is closed.
- The surprise equals that six-hour price minus the median six-hour price over the 28 prior delivery days. The rolling baseline excludes D. Only complete six-hour blocks enter the signal.
- PJM inputs are the pinned 2018–2023 pilot panels plus a new pinned 2024–2026 PJM-RTO extension in `data/curated/power-equity/pjm_da_2024_2026.csv`. The collector and manifest are `collect_pjm_extension.py` and `data/manifests/power_equity_pjm.json`; raw response bytes are retained under ignored `data/raw/power-equity/pjm/`. The PJM archive cutoff interrupted the first hour of December 17, 2024, but that afternoon's six-hour signal is complete. Equity inputs are the existing hashed yfinance adjusted-open snapshot in `data/manifests/momentum_equities.json`. `output/summary.json` records SHA-256 hashes of the normalized PJM panels, extension, and equity snapshot. The DA archive is current-vintage; the repo does not have the exact historical posting timestamp and version of every daily quote. Its normal publication schedule supports the next-open clock, but the archived values do not prove what each trader saw then.
- The historical equity map's PEG relationship starts March 1, 2018; earlier days are excluded. Adjusted stock prices are also current-vintage and can reflect later corporate actions.

## Backtest

Five rules were fixed before looking at their results in this test. Each holds PEG after a qualifying signal; otherwise it holds XLU:

| Rule | PEG when… |
| --- | --- |
| `high_surprise_15` | DA surprise above $15/MWh |
| `high_surprise_25` | DA surprise above $25/MWh |
| `low_surprise_15` | DA surprise below −$15/MWh |
| `low_surprise_25` | DA surprise below −$25/MWh |
| `high_level_75` | DA six-hour mean above $75/MWh |

At each eligible open, the portfolio holds one stock or XLU until the next exchange open. It pays an assumed 10 basis points per dollar traded: 20 bps to switch one asset for the other. Development is March 2018–December 29, 2022; validation is calendar 2023. The December 30 entry is excluded from development because its return ends at the January 3 open. The validation portfolio starts fresh on January 3 and pays its initial entry cost. The rule with the highest development mean daily net excess over XLU is displayed as the selected candidate. **All five had negative development excess; the sensible development choice is simply XLU.** The selected candidate is shown to test the best signal anyway. The 2023 data were examined elsewhere in this project, so it is not an untouched holdout.

| Rule | Dev annualized mean excess vs XLU | 2023 annualized mean excess vs XLU | 2023 PEG days |
| --- | ---: | ---: | ---: |
| High surprise $15 | −4.57 pp | −2.64 pp | 35 |
| High surprise $25 | −3.60 pp | −2.03 pp | 15 |
| Low surprise $15 | −1.45 pp | −0.54 pp | 13 |
| **Low surprise $25, best candidate** | **−0.55 pp** | **+1.88 pp** | **5** |
| High DA level $75 | −3.77 pp | −1.21 pp | 7 |

The best candidate's 2023 compounded return is **−6.16%**, versus **−7.89% for XLU**. Its mean daily excess is +0.0075 percentage points, with a five-lag HAC 95% interval of **−0.0049 to +0.0198 percentage points** and two-sided p = **0.236**. It enters PEG on only **January 3–9, 2023**, one continuous episode. That week cannot support an independent-event inference. On those five dates PEG's next-open excess over XLU averages +0.43%, while CEG's averages **−0.76%**. The 5- and 20-session comparisons in `summary.json` are descriptive because their windows overlap heavily.

### Fixed rules in 2024–2026

The original development choice is carried forward without changing a threshold. The PEG rotation earns **12.15% annualized** on 732 eligible sessions, versus **15.30% for XLU**, with annualized mean excess **−2.71 percentage points** (five-lag HAC p = 0.146). Its 28 PEG days occur in 2025–2026; there are no PEG signals in 2024. All five rules lag XLU in this later period:

| Rule | Later annualized mean excess vs XLU |
| --- | ---: |
| High surprise $15 | −10.95 pp |
| High surprise $25 | −8.68 pp |
| Low surprise $15 | −4.78 pp |
| Low surprise $25 | −2.71 pp |
| High DA level $75 | −6.90 pp |

Applying that same fixed low-surprise rule to **CEG instead of PEG** is an exploratory issuer check, prompted by the differing stock response. In 2023 it earns **−11.71%** versus XLU's −7.89%. In 2024–2026 it earns **19.00% annualized** versus XLU's 15.30%, but its mean daily excess has a HAC p = **0.203** and only **28** CEG days. CEG buy-and-hold earns **31.21% annualized** over that later period, so the rotation also fails to beat simply holding CEG. This CEG comparison was made after seeing the PEG result and is not a clean separate validation.

## Damage checks

- Remove the top 10% of calendar days by selected-rule excess (25 of 250): mean excess on the remaining days is **−0.0023 percentage points/day**. Remove the best of the five PEG signal days: the other four average +0.20 percentage points, still one January episode. Remove that episode entirely and the rule is effectively XLU for 2023.
- With zero switching cost, the selected rule's 2023 CAGR is −5.87%; with 10, 25, and 50 bps per dollar traded it is −6.16%, −6.58%, and −7.29%. The high-surprise-$15 rule has +3.91 pp annualized excess before costs in 2023 but −2.64 pp after the assumed 10 bp cost; it switches assets 32 times that year.
- All five rules also have negative annualized excess over XLU when 2022 is excluded from development. A single year's later reversal does not repair that result.
- Remove the best 10% of all later calendar days for the selected PEG rule (74 of 732): the remaining mean excess is **−0.0215 percentage points/day**. For the exploratory CEG version, removing its best three of 28 active days reduces active-day mean excess from **+0.42% to +0.03%**.

**Conclusion:** the aligned equity test does not show a robust power-price signal. The five 2023 PEG entries belong to one week and do not corroborate in CEG; the fixed PEG rule loses to XLU again in 2024–2026. CEG's later result is exploratory, statistically uncertain, and concentrated in three days. A localized price signal tied to each company's unhedged assets would be a different, more demanding experiment. Prospective timestamped feed capture would also remove the remaining publication-vintage ambiguity.

## Reproduce

```powershell
python -m strat.power_equity.study
python -m strat.power_equity.test_study
```

`output/daily_decisions.csv` records every primary PEG signal, position, cost, and next-open outcome. `output/summary.json` records all rules, the later years, the exploratory CEG check, and damage checks. To recollect the later PJM source bytes with a configured `PJM_API_KEY`, run `python -m strat.power_equity.collect_pjm_extension` first; this is unnecessary for an offline replay of the tracked curated extension.

## Sources

- [PJM day-ahead feed definition and normal posting window](https://dataminer2.pjm.com/feed/da_hrl_lmps/definition)
- [PJM Manual 11 auction timetable](https://www.pjm.com/-/media/DotCom/documents/manuals/m11.ashx)
- [PJM 2018–2023 raw snapshots](../../data/raw/trip-response/), [later-feed manifest](../../data/manifests/power_equity_pjm.json), and [reviewed owner map](../../data/curated/equity-mapping/exposures.csv)
- [Pinned adjusted equity-price manifest](../../data/manifests/momentum_equities.json)
