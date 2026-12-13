# Pitch: Is a nuclear reactor trip a good signal for the PJM spread?

**Verdict: no, not as a standalone signal.** Across 36 unplanned reactor trips in PJM (2018–2023), the real-time minus day-ahead (RT−DA) spread after a trip is statistically indistinguishable from the spread after a random hour. The one large effect in the data is a single trip during Winter Storm Elliott, which cannot be separated from the storm itself.

*Individual analysis. Code: [`research/signal_stats.py`](research/signal_stats.py) · Results: [`reports/signal_stats.json`](reports/signal_stats.json). It builds on the team's event-level estimates in [`reports/pjm_trip_response.json`](reports/pjm_trip_response.json).*

---

## 1. The hypothesis

An unexpected reactor trip removes about 1 GW of generation. Day-ahead prices could not have priced it in, so the **real-time price should rise above day-ahead, and the spread should widen**. If that happens reliably, a trip notice is a tradeable signal.

**Test:** for each trip, compare the mean spread over the 6 hours after onset with the 6 hours before. Subtract the same change at the same weekday and hours in up to 4 weeks on either side. The result is the *adjusted spread change* in $/MWh. Zero means no effect.

## 2. The data

| Sample | Trips | Role |
| --- | ---: | --- |
| 2018–2022 | 31 | development |
| 2023 | 6 | validation (held out) |
| Dec 24, 2022 (Elliott) | 1 of the 31 | **+$905/MWh**, during a PJM max-generation emergency |

Trips come from NRC event notices that were manually reviewed. Prices are PJM RTO hourly LMPs. The Elliott trip is analysed separately because the storm and the trip overlap in time and cannot be disentangled.

## 3. Results

| Sample | n | Mean | Median | Trips with spread widening | 95% bootstrap CI for the mean | p (sign-flip permutation) |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| 2018–22 with Elliott | 31 | +29.25 | +2.67 | 17 | [−7.5, +92.5] | 0.50 |
| 2018–22 without Elliott | 30 | +0.06 | +1.37 | 16 | [−10.0, +10.3] | 0.99 |
| 2023 (validation) | 6 | −3.42 | −2.05 | 1 | [−7.0, −1.0] | 0.06 |
| **Pooled without Elliott** | **36** | **−0.52** | **−0.72** | **17** | **[−8.9, +8.0]** | **0.91** |

(Wilcoxon signed-rank, t-test and sign test agree: pooled p = 0.94, 0.91 and 0.87.)

![Individual trips](reports/figures/trip_events.png)

**What this says**

- **Even with Elliott included, the effect is not significant** (p ≈ 0.5). The mean of +$29 comes from one point and the confidence interval spans zero. The median trip moves the spread by about $1–3.
- **Without Elliott the mean is zero.** Half the trips widen the spread and half narrow it (17 of 36).
- **The direction is wrong in 2023.** Five of six validation trips *narrowed* the spread. This is borderline significant (p = 0.06) with n = 6 and is not evidence of a reverse signal. Development and validation are not significantly different from each other (permutation p = 0.70), so there is no sign the effect changed between samples.
- **Real-time price level shows nothing either** (pooled mean +$2.5, p = 0.60), so the null is not caused by the spread construction.

## 4. Placebo test: do trips differ from random hours?

Standard tests treat the comparison weeks as a perfect baseline. They may not be. I ran the team's own estimator on **210 random pseudo-trips** that sit at least 3 days from any real trip candidate. The pseudo-trips use the real trips' time-of-day distribution.

![Placebo null](reports/figures/placebo_null.png)

| | Random hours (n = 210) | Real trips (n = 36) |
| --- | ---: | ---: |
| Median adjusted spread change | −1.5 | −0.7 |
| Robust SD (MAD-based) | 6.5 | 9.2 |
| Fraction > 0 | 41% | 47% (17/36) |

- A real trip's adjusted spread is only 56% likely to exceed a random hour's, against 50% for no signal (AUC = 0.56).
- The pooled median of the 36 trips is well within the placebo distribution (p = 0.73). The pooled mean is likewise unremarkable (p = 0.94).
- Trips are slightly *more dispersed* than random hours (robust SD 9.2 against 6.5). That would fit trips clustering in tight or volatile grid conditions, but it is not a directional effect.

## 5. Statistical power: how big an effect could we have missed?

With n = 36, and noise taken from the placebo distribution, the minimum detectable mean shift at 80% power is about **$3 (robust SD) to $9 (raw SD)/MWh**. A true effect of a few dollars per MWh would sit near or below our resolution. A $20+ effect, large enough to trade on, would almost certainly have shown up in the median. It did not.

The single-trip noise is about $7–19/MWh, far larger than the median trip effect of $1–3. So even if a small true effect exists, **one trip notice does not tell you which way the spread will move.**

## 6. Caveats (read before relying on this)

1. **Elliott is a real puzzle, not noise.** If trips during grid emergencies matter, the signal would be conditional (trip *and* tight reserves), and this study has n = 1 such case.
2. **The placebo mean test for the Elliott sample is invalid.** My placebo draws exclude ±3 days around real trips, so they exclude the storm. It reports p < 0.0001 for "dev with Elliott", which is an artefact. The permutation p of 0.50 is the right number there.
3. **Physical onset times are learned after the fact.** A real strategy would have to act on the public NRC notice, which can lag the trip. Notice timing is not tested here.
4. **No trading test.** Execution prices, costs and returns are out of scope. Day-ahead posting times are unverified, so the 2024–2025 forecast holdout is untouched.
5. **Overlapping comparison weeks and a fixed 6-hour window.** The window choice was not tuned, which is good, but also not varied. Window sensitivity is not tested.
6. **Multiple looks.** I report one primary outcome (spread) and one secondary (RT price). Neither is significant, so multiple testing cannot create a false positive here.

## 7. Recommendation

| Option | Verdict |
| --- | --- |
| Trade on trip notices alone | **No.** Effect is about zero with large per-trip noise. |
| Drop nuclear data entirely | **No.** Trips are rare, so the study is underpowered for small effects. |
| **Test conditional use: trips when reserves are tight or load is high** | **Yes.** This is the only place the data hint at an effect (Elliott), and it needs more than one example. |
| Test as a *forecast feature* (spread forecast error with vs. without outage data) | **Yes.** This is the proper use of the data, once DA posting times are verified. |

## 8. Reproduce

```sh
# Python 3.12 with numpy, pandas, scipy, matplotlib
python research/signal_stats.py
```

Seeded (`20261212`). It reads the committed curated panels and writes `reports/signal_stats.json`, `reports/placebo_events.csv` and `reports/figures/`.
