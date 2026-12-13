# Pitch: Is a nuclear reactor trip a good signal for PJM electricity prices?

**Answer: no, not as a standalone signal.** After an unplanned reactor trip, the PJM real-time minus day-ahead price spread behaves like it does after a random hour, whether you act instantly or with a delay of up to 12 hours.

*Individual analysis. Data provenance: every number is computed from the team's published trip estimates (each trip checked against its official NRC notice by an AI reviewer, recorded as "Codex" in the ledger; no human sign-off is recorded) and hourly panels (repo commit `44e02e5`, 2026-12-12). I did not re-download anything.*

---

## 1. Start with the simplest hypothesis

The full project idea is a chain of three links:

> **(A)** environmental data predicts reactor deratings → **(B)** a derating cuts regional supply → **(C)** prices move in a way a trader could exploit

Building A before B and C is risky. If C fails even when we know the derating perfectly, then predicting it from weather cannot create value. So this pitch tests **only link B→C under perfect information:**

> *If we know exactly that an unplanned reactor trip happened, how much does that change PJM prices, and can it explain the gap between the day-ahead price and the real-time price?*

This is a **ceiling test**. A real forecaster would know less than we do here, so if the ceiling is low, the idea is dead before we build the weather model.

## 2. How the data is collected, and what time means here

A trade can only use information that was public at the time. Three clocks are involved:

| Clock | Source | Used here | Caveat |
| --- | --- | --- | --- |
| **Trip onset** | NRC event notice, checked by an AI reviewer (ledger shows "Codex") | Yes, to place the event | Learned after the fact. For the 12 MISO trips (section 8) the NRC was notified a median of about 3 hours after onset (range 0.9 to 4.7 h). When a notice becomes publicly visible is unverified. |
| **Real-time price** | PJM hourly LMP, node 1 (PJM-RTO) | Yes | Revisable. A settled-price check on 2023 changes nothing material (mean −3.58 vs −3.42). |
| **Day-ahead price** | PJM hourly LMP, node 1 | Yes | Posting times are **not verified** for historical days, so a true forecast test is blocked. |

Because the notice timing is uncertain, section 6 re-runs everything with a delay between the trip and the moment a trader could act.

## 3. The perfect-information test

**Method.** For each trip, take the mean spread over the 6 full hours after onset minus the 6 full hours before. Subtract the same change at the same weekday and hours in up to 4 weeks on either side. The result is the *adjusted spread change* ($/MWh). Zero means no effect.

**Sample.** Every trip is unplanned by construction: the team's ledger keeps only unplanned, in-PJM trips that began at 90% power or more, and all are marked "not known in advance". That is 31 trips in 2018–2022 (development) and 6 in 2023 (validation). **One trip, on Dec 24, 2022 (Winter Storm Elliott), moved the spread by +$905/MWh** during a PJM maximum-generation emergency, and I analyse it separately.

| Sample | n | Mean | Median | Widened | 95% bootstrap CI (mean) | Permutation p |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| 2018–22 with Elliott | 31 | +29.25 | +2.67 | 17 | [−7.5, +92.5] | 0.50 |
| 2018–22 without Elliott | 30 | +0.06 | +1.37 | 16 | [−10.0, +10.3] | 0.99 |
| 2023 validation | 6 | −3.42 | −2.05 | 1 | [−7.0, −1.0] | 0.06 |
| **All 36, without Elliott** | **36** | **−0.52** | **−0.72** | **17** | **[−8.9, +8.0]** | **0.91** |

(Wilcoxon, t-test and sign test agree: p = 0.94, 0.91, 0.87. Real-time price level alone is also null: mean +$2.5, p = 0.60.)

![Individual trips](reports/figures/slide_1_trips.png)

![Winter Storm Elliott](reports/figures/slide_5_elliott.png)

- Even **with** Elliott the result is not significant (p ≈ 0.5). The +$29 average is one data point.
- Without it the mean is about zero and trips split roughly half and half.
- Development and validation do not differ significantly (p = 0.70). The 2023 dip (5 of 6 negative, p = 0.06) is too small a sample to read as a reverse signal.

## 4. Is "nothing" really nothing? Placebo test and power

The comparison weeks might be a poor yardstick, so I ran the same estimator on **210 random non-trip hours**, at least 3 days from any real trip candidate.

![Placebo null](reports/figures/slide_2_placebo.png)

- A real trip beats a random hour only **56%** of the time (50% means no signal).
- The 36 trips' median sits well inside the random-hour distribution (p = 0.73).
- **Power:** with 36 trips the smallest effect I could reliably detect is about **$3 to $9/MWh**. A tradeable effect of $20 or more would have shown up. Per-trip noise is $7 to $19, much larger than the median trip effect of $1 to $3, so **one trip notice does not tell you which way the spread will go.**

## 5. Confounders and unplanned-only

A cold snap can raise demand **and** cause a trip, so a price rise could be the weather, not the trip. What the data lets me check:

| Check | Result |
| --- | --- |
| Compare against the 2 control weeks with the most similar temperature, dew point and load (team's check) | 2018–22 without Elliott: +$0.09. 2023: −$4.10. Same conclusion. |
| Control weeks must avoid other trip candidates; trips near other candidates are dropped | Applied by the team's estimator (3 development trips dropped) |
| Split the 36 trips by pre-trip load (above/below the median, ~86 GW), 18 each | High load: mean −$4.34, median +$0.13. Low load: mean +$3.31, median −$1.96. Neither is significant (p = 0.52, 0.84). |
| Unplanned only | All 36 trips are unplanned by construction, so there is no planned-outage contamination |

**What I could not do:** separate trip and weather on Elliott, where both happened together. That is exactly the case the mentor's confounder warning describes, and a single example cannot settle it.

## 6. Trading timing: what if you can only act after the notice?

A trader reacts only once the trip is public. I delayed the start of the 6-hour "after" window by 0 to 12 hours, re-scoring all 36 trips with the team's estimator. The pre-trip baseline is unchanged.

| Delay before acting | Spread: mean | Spread: median | Real-time price: mean | RT: median | RT: trips up | RT p |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 h | −0.52 | −0.72 | +2.48 | −0.10 | 18/36 | 0.59 |
| 1 h | +0.85 | +0.61 | +4.17 | +1.19 | 19/36 | 0.31 |
| 2 h | −0.33 | +1.60 | +3.29 | +2.37 | 22/36 | 0.22 |
| 3 h | −1.12 | +1.70 | +2.72 | +2.86 | 21/36 | 0.26 |
| 6 h | −1.87 | +0.39 | +0.86 | +3.35 | 21/36 | 0.78 |
| 12 h | +0.02 | −0.53 | −1.60 | +1.86 | 24/36 | 0.82 |

![Delay test](reports/figures/slide_3_delay.png)

**Reading it.** Nothing is significant at any delay. The real-time price median is mildly positive at 1 to 6 hours (+$1 to +$3), but the means are noisy, the best p-value is 0.22, and I ran 12 tests, so a result this size is expected by chance. **A trade also cannot be built on the spread**: day-ahead positions close the day before, so after a trip you can only trade real-time exposure. Even there the evidence is too weak to size a position.

## 7. Verdict, and what comes next in the right order

| Question | Answer |
| --- | --- |
| Do unplanned trips move the RT−DA spread? | **No detectable effect** (mean −$0.52, CI −$9 to +$8) |
| Does acting with a delay help? | **No.** Nothing significant at 0 to 12 hours. |
| Could weather be hiding a real effect? | Matching on weather and load and splitting by load change nothing |
| Is the study powerful enough? | Yes for effects of $9 or more, marginal for $3 |
| What is still open? | Trips during **grid stress** (Elliott, n = 1), and whether trip data improves a **spread forecast** |

**Recommended sequence (follows the perfect-information-first logic):**

1. **Finish the perfect-information forecast test.** I tested the price-response half. The second half is whether knowing about trips lowers the *error* of a day-ahead-vs-real-time spread forecast. The code exists (`src/backtests/pjm_oracle.py`) but I did not run it, and it needs verified day-ahead posting times, which PJM has to supply.
2. **Test trips only under grid stress** (low reserves, extreme load). The data hints at an effect only there, from one event.
3. **Extend the MISO check** (done at small scale in section 8) with weather and load matching and a placebo test, and add more trips as they occur.
4. **Only if 1 to 3 show value,** build the environmental leading-indicator model (link A). The 2024–2025 holdout stays sealed until then.

## 8. Out-of-sample check: MISO

To get more trips and an independent market, I applied the same estimator to 11 unplanned MISO trips (2023 to 2025), using the average price of MISO's eight trading hubs. Details are in `reports/miso_analysis.html`.

| Sample | n | Mean | Median | Widened | 95% CI (mean) | Permutation p |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| MISO | 11 | +0.32 | -0.42 | 4 | [-2.4, +3.3] | 0.85 |
| PJM (no storm trip) | 36 | -0.52 | -0.72 | 17 | [-9.0, +7.9] | 0.91 |
| **PJM + MISO** | **47** | **-0.32** | **-0.42** | **21** | **[-6.9, +6.4]** | **0.93** |

![MISO vs PJM](reports/figures/slide_4_miso.png)

- The second market agrees: no consistent widening. Pooling narrows the interval to about ±$6.5.
- Delays of 0 to 6 hours, including each trip's own NRC notification delay, are also not significant. One Louisiana trip (Waterford, 2024-06-16) creates a +$99 outlier at delays of 3 hours or more.
- Limits: only 11 trips, no MISO weather or load matching, no MISO placebo test, hub-average price.

## 9. Caveats

- **Small sample.** 36 trips over six years. This is the main limit.
- **Hindsight onset.** Real notice timing is unknown, which is why section 6 exists.
- **No trading P&L.** No execution prices, fees or position sizing were tested.
- **Elliott placebo artefact.** My random hours avoid the storm days, so the placebo p-value for the sample *including* Elliott is meaningless. Use the permutation p of 0.50.
- **Lag tests are exploratory** (12 comparisons, no correction).
- **Fixed 6-hour window.** Other window lengths were not tried.

## 10. Reproduce

```sh
# Python 3.12 with numpy, pandas, scipy, matplotlib; no API key needed
python research/signal_stats.py     # tests, placebo, power, figures
python research/lag_strategy.py     # delay sensitivity and load split
python research/miso_collect.py     # MISO trips and prices (downloads; no key needed)
python research/miso_study.py       # MISO analysis, pooled with PJM
```

Both are seeded (`20261212`) and read the committed panels. Outputs: `reports/signal_stats.json`, `reports/lag_strategy.json`, `reports/placebo_events.csv`, `reports/figures/`. A plain-English walkthrough of the whole repo is in `reports/explainer.html`.

---

## Suggested talk track (about 6 minutes)

1. **(30 s) Question.** "If a reactor suddenly trips, can we trade the price move?"
2. **(45 s) Simplest first.** Show the 3-link chain, say we only test the last link with perfect knowledge.
3. **(45 s) Data and clocks.** Onset vs notice vs price posting. Mention that the NRC itself is notified about 3 hours after a trip.
4. **(90 s) Result.** The strip chart. "One storm trip drives the whole average. Without it the mean is $0."
5. **(60 s) Is it noise?** The placebo chart: "A real trip looks like a random hour."
6. **(45 s) Confounders and delay.** Weather matching, load split, 0 to 12 h delay table: all null.
7. **(45 s) Verdict and next steps.** The four-step order from section 7.
