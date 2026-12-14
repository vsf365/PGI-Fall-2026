# Reactor-to-equity mapping for the reviewed PJM trips

## What is mapped

The 2018–2023 reviewed trip ledger contains 40 eligible events at 20 reactor units (14 sites). Two source-review agents built separate dated ownership/security files, and a third agent audited the combined result. The assembled [exposures.csv](exposures.csv) has 121 relationship rows. All 40 event timestamps have direct/co-owner shares adding to 100% and a dated public-security or explicit no-public-security outcome. The structural and event-coverage checks report zero exceptions in [qa.json](qa.json) and [mapping_exceptions.csv](mapping_exceptions.csv).

| Event-date outcome | Events | Notes |
| --- | ---: | --- |
| At least one public security | 29 | EXC, CEG, PEG, BRK.B, AEP, D, or TLNE, with co-owners retained separately |
| No defensible direct listed security | 11 | FirstEnergy Solutions/Energy Harbor periods and private Talen periods |

The [event_coverage.csv](event_coverage.csv) gives the ticker(s) and owner-share total for each event. A ticker in this table means a sourced **corporate ownership connection**, not a measured stock-price effect or an issuer earnings sensitivity.

## Why the dates matter

- Exelon's generation business moved to Constellation on February 1, 2022; CEG began regular-way trading February 2. Earlier trips map to EXC and later trips to CEG. [Constellation separation filing](https://investors.constellationenergy.com/static-files/e1fa6d18-85c4-407f-9073-82f3cfc82bd2); [2022 annual report](https://www.sec.gov/Archives/edgar/data/1868275/000186827523000014/ceg-20221231.htm).
- Peach Bottom and Salem have two public parents because they have co-owners. Quad Cities has a 25% MidAmerican co-owner, making BRK.B a highly diluted indirect connection. Detailed plant and corporate-chain evidence is in [exelon_sites.md](../../../research/equity_mapping/exelon_sites.md) and [other_sites.md](../../../research/equity_mapping/other_sites.md).
- FirstEnergy said its bankrupt nuclear entities were deconsolidated as of March 31, 2018. The 2019–2023 trips at Beaver Valley, Davis-Besse, and Perry are not assigned mechanically to FE or to later acquirer VST. [FirstEnergy investor letter](https://www.sec.gov/Archives/edgar/data/1031296/000103129618000021/ex991investorletter04022018.htm); [2019 NRC/Federal Register owner notice](https://www.govinfo.gov/content/pkg/FR-2019-06-27/pdf/2019-13699.pdf).
- Talen went private in 2016. Its new common shares began OTC trading as TLNE on June 23, 2023, so only the November 2023 Susquehanna trip in this sample maps to TLNE. [2016 take-private filing](https://www.sec.gov/Archives/edgar/data/1161976/000119312516786494/d306108d8k.htm); [2023 trading announcement](https://ir.talenenergy.com/news-releases/news-release-details/talen-energy-corporation-announces-listing-otc-pink-market).

## Research status and next test

`reviewed` denotes agent source review and structural checks, not human sign-off. Security IDs are internal CIK/share-class keys rather than vendor permanent identifiers. The site IDs are internal slugs, not EIA plant codes. Percent ownership is **not** the fraction of a public company's profit exposed to a reactor: regulated recovery, hedges, power contracts, and company scale still need assessment. Some minority interests are supported by later corroborating documents and should be rechecked against archival filings if the mapping is expanded beyond these 40 dates.

No stock prices or abnormal-return estimates are in this result. The next experiment should obtain corporate-action-adjusted security histories (including OTC TLNE), identify the earliest **public** outage disclosure for each trip, align that timestamp to the applicable equity trading session, and compare issuer returns with market and utility/generator benchmarks. Keep company news and earnings on the same day as explicit confounders.

Reproduce from the repository root:

```powershell
python -m research.equity_mapping.build_universe
python research/equity_mapping/build_exelon_sites.py
python research/equity_mapping/build_other_sites.py
python -m research.equity_mapping.assemble
```
