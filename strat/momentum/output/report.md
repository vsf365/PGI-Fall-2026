# Reactor-owner stock momentum: apparent return, failed alpha test

## Question and scope

Can trailing stock-price momentum select listed parents of U.S. nuclear plants
that outperform a passive exposure? This test uses a **fixed research basket
of 19 ticker histories** attached to owners in the 2023 EIA-860 nuclear unit
table. It is a price strategy, **not** a reactor-outage announcement strategy.
The basket is retrospective. The final [2023 EIA-860 data were released on
September 23, 2024](https://downloads.regulations.gov/EPA-R06-OAR-2021-0029-0106/content.pdf#page=1),
so January–September 2024 cannot be called a point-in-time test of a basket
constructed from that final file.

The five candidate rules, 2018–2023 development period, January 2024–November
2026 chronological validation period, and 10 basis point **one-way cost per
dollar traded** were fixed in `strat/momentum/config.json` before downloading
the long price series. This was a historical holdout, not a prospective live
trial. The academic motivation is the [3-to-12-month stock momentum finding](https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1540-6261.1993.tb04702.x)
and the [standard prior-month-12-to-month-2 sort](https://mba.tuck.dartmouth.edu/pages/Faculty/ken.french/Data_Library/det_mom_factor_daily.html).

## Execution and controls

At the last close of month *t−1*, rank eligible stocks by an adjusted-close
lookback. For the selected `mom_12_1_top5` rule, use the return from month
*t−13* close through month *t−2* close, skipping the latest complete month.
Buy the five highest-ranked names equally at the **first open of month t**;
sell/rebalance at the following month's first open. A stock needs valid past
prices and an entry open to be eligible. The study stops with an error if a
selected stock lacks an exit open; no delisting return is silently dropped.
Adjusted prices include dividend and split effects at the download vintage.
The price collector removes vendor bars before the verified trading starts of
CEG, EVRG, TLNE, and VST; the dates and primary-source links are in
`config.json`. In particular, the vendor had backfilled EVRG prices before
the June 2018 merger and TLN prices before TLNE started trading OTC.

The passive controls are SPY, XLU, and a monthly-rebalanced equal-weight
basket of available mapped issuer stocks. The basket pays the same assumed
trading cost. Rebalance cost uses actual drifted portfolio weights. We selected
the candidate with the highest **development mean monthly excess return over
the equal-weight basket**; the validation period did not choose the rule.
All five validation results are shown below to expose selection risk.

| Rule, net of 10 bp trading cost | Development CAGR | Validation CAGR | Validation annualized arithmetic excess vs equal-weight basket | HAC two-sided p vs basket |
| --- | ---: | ---: | ---: | ---: |
| **12–1, top 5 (selected)** | 9.2% | 29.8% | +7.2 pp | 0.397 |
| 12–1, top 3 | 8.8% | 42.0% | +19.3 pp | 0.246 |
| 6–1, top 3 | 3.1% | 45.5% | +21.0 pp | 0.223 |
| 6–1, top 5 | 5.8% | 29.0% | +6.1 pp | 0.509 |
| 3–0, top 3 | 1.2% | 27.9% | +6.9 pp | 0.631 |
| Equal-weight basket | 8.0% | 23.2% | reference | — |
| XLU buy and hold | — | 14.9% | — | — |
| SPY buy and hold | — | 17.7% | — | — |

The selected rule had **29.8% validation CAGR**, but its mean excess return
over the equal-weight basket was **+7.2 percentage points a year**, with a
Newey–West/HAC 95% interval of **−9.4 to +23.8 pp** and p=**0.397**. Against
XLU the mean excess was +14.3 pp/year (95% interval −6.5 to +35.1,
p=0.177). These intervals include zero. A three-month circular block
bootstrap gives p=0.403 against the basket. Looking at the **best of all five
validation rules**, a joint block-bootstrap max test gives familywise
p=**0.168** against the basket. None establishes alpha under these tests.

## Attempts to break the result

| Damage check | Result for the development-selected 12–1 top-5 rule |
| --- | --- |
| After the 2023 EIA file became public (October 2024–November 2026, 26 months) | CAGR 6.2%; annualized mean excess **−3.7 pp** vs the same-stock basket and +1.0 pp vs XLU; both HAC intervals span zero. |
| Leave out 2024 | Annualized mean excess **−5.1 pp** vs basket and −2.6 pp vs XLU in the remaining 23 months. |
| Remove the best 10% of monthly holding periods (four of 35) | The strategy's CAGR on the other 31 months falls to **7.8%**, versus **12.4%** for the equal-weight basket on those same months. Setting the four strategy returns to zero while retaining all 35 calendar months gives **6.9% CAGR**. Three removed months are in 2024. |
| Leave out VST and CEG from the universe, without retuning | CAGR 20.5%; mean excess **+0.8 pp/year** vs the restricted equal-weight basket, p=0.855. |
| Leave out VST, CEG, and TLNE | Mean excess **+0.7 pp/year** vs restricted basket, p=0.775. |
| Increase one-way trading cost from 10 to 50/100 bp | CAGR falls from 29.8% to 27.3%/24.2%; this is a cost assumption, not observed execution. |
| Regress on [French market, size, value, and momentum factors](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) | Annualized intercept +16.0 pp, 95% interval −10.5 to +42.4, p=0.236 (34 matched months). XLU plus momentum: +9.2 pp, p=0.293. |

The selected rule gained **91.1% in 2024**, **16.3% in 2025**, and **lost
3.6% from January through November 2026**. VST, TLNE, and CEG are the three
largest positive arithmetic return contributors. Two thousand random-ranking
portfolios drawn from the same monthly eligible names exceeded the selected
rule's holdout CAGR about **4.2%** of the time. That diagnostic is sensitive
to the 2024 rally, does not repair the source-timing problem, and is not a
substitute for the benchmark, factor, and familywise tests.

## Conclusion

**A profitable historical path was found, but alpha was not established.**
The positive full-holdout result depends on a concentrated 2024 regime,
includes months before the final ownership source was public, and fails to
beat the same-stock basket in the later source-available period. There is
no evidence here that nuclear outages caused these stock moves or that a
reactor information signal could have traded them. The raw price series is
current-vintage adjusted data; it omits bid/ask spread, market impact,
borrow/short costs (the tested rule is long-only), and taxes. Talen traded
OTC as TLNE before its [July 2024 Nasdaq listing as TLN](https://ir.talenenergy.com/static-files/40e47170-63c5-4d6f-9817-6e36c70625fa#page=6),
so early trading costs may exceed the assumed 10 bp. French calendar-month
factors do not exactly match the strategy's first-open-to-first-open return
windows. The 2024–2026 data have now been examined; any revised rule needs
a new untouched period or prospective paper-trading record.

The exact month returns, holdings, test statistics, and damage checks are in
`monthly_returns.csv`, `summary.json`, and `damage.json`. The tracked price
and factor manifests hold source URLs, retrieval vintages, and SHA-256 hashes;
raw snapshots under `data/raw/` are ignored by Git.
