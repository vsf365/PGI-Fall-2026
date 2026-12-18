# Merchant and ownership-transition ticker research

Scope: the assigned owner names in EIA's August 2025 reactor ownership table,
with event-date checks for 2018–2023. Structured intervals are in
[`ticker_merchant.csv`](ticker_merchant.csv). Dates are start-inclusive and
end-exclusive. A parent ticker identifies an ownership connection, not the
size or sign of an issuer's earnings response to an outage. `EDF` is the
Euronext Paris symbol; `EDF.PA` is the Reuters/Yahoo-style market-data symbol.

## High-impact changes hidden by the EIA table

**South Texas Project:** The EIA page still lists NRG Texas Power for 44% of
STP. NRG's [November 2023 SEC 8-K](https://www.sec.gov/Archives/edgar/data/1013871/000110465923113388/tm2329536d1_8k.htm)
says its sellers transferred the 44% interest in NRG South Texas LP to
Constellation on **November 1, 2023**. NRG's
[2018 10-K](https://www.sec.gov/Archives/edgar/data/1013871/000101387119000007/nrg201810-k.htm)
and [2022 annual report](https://www.sec.gov/Archives/edgar/data/1013871/000110465923033010/tm238027d2_ars.pdf#page=151)
document its earlier 44% share. For an STP outage after that transfer, the
44% listed-parent candidate is `CEG`; `NRG` would be a stale assignment.
Constellation's [annual report](https://www.sec.gov/Archives/edgar/data/1868275/000155278125000092/e25017_ceg-ars.pdf#page=107)
confirms the acquisition. An owner-name-only join cannot represent this
within-year transaction.

**CENG/EDF:** Before **August 6, 2021**, EDF held 49.99% of Constellation
Energy Nuclear Group (CENG) and Exelon Generation held 50.01%. CENG owned
Calvert Cliffs, Ginna, Nine Mile Point 1, and 82% of Nine Mile Point 2. The
[NRC transfer evaluation](https://adamswebsearch2.nrc.gov/webSearch2/main.jsp?AccessionNumber=ML21277A248)
and [Exelon 2016 10-K](https://www.sec.gov/Archives/edgar/data/1168165/000119312517039639/d339405d10k.htm)
support those shares. EDF [completed the sale](https://www.edf.fr/en/the-edf-group/dedicated-sections/journalists/all-press-releases/edf-completes-sale-of-its-interest-in-ceng)
on August 6, 2021. EDF's
[2022 registration document](https://www.edf.fr/sites/groupe/files/2024-04/edf-urd-annual-financial-report-2022-en-update.pdf#page=585)
identifies its Paris listing and `EDF.PA` Reuters code; EDF's
[June 2023 release](https://www.edf.fr/sites/groupe/files/epresspack/5367/PR_Squeeeze-out-08.06.2023.pdf#page=1)
confirms delisting on June 8, 2023. EDF is a valid foreign listed-parent
candidate for those specific reactors before August 2021. Applying the EIA
page's later 100% Constellation ownership to those years would erase it.

**Exelon/Constellation:** Exelon's generation business mapped to `EXC`
until the February 1, 2022 separation; Constellation's `CEG` began regular
trading February 2. The existing
[Exelon-site review](../equity_mapping/exelon_sites.md) documents the NRC
license transfer, [separation filing](https://investors.constellationenergy.com/static-files/e1fa6d18-85c4-407f-9073-82f3cfc82bd2),
and [CEG 2022 10-K](https://www.sec.gov/Archives/edgar/data/1868275/000186827523000014/ceg-20221231.htm).
The EIA 2025 `Constellation Nuclear` label must not be used as a direct 2018
`CEG` ticker.

**Energy Harbor:** FirstEnergy said it deconsolidated the bankrupt nuclear
entities in March 2018 in its
[April 2018 investor letter](https://www.sec.gov/Archives/edgar/data/1031296/000103129618000021/ex991investorletter04022018.htm).
The existing [non-Constellation review](../equity_mapping/other_sites.md)
finds no defensible `FE` or other listed parent for the 2019–2023 Beaver
Valley, Davis-Besse, and Perry trips. A [2020 NRC license record](https://adamswebsearch2.nrc.gov/webSearch2/main.jsp?AccessionNumber=ML20136A353#page=7)
says the licenses moved on **February 27, 2020** from FirstEnergy Nuclear
Generation LLC to Energy Harbor Nuclear Generation LLC under a new privately
held Energy Harbor Corp. A [separate NRC review](https://adamswebsearch2.nrc.gov/webSearch2/main.jsp?AccessionNumber=ML20164A230#page=3)
confirms that parent and date; [FirstEnergy's 2020 filing](https://www.sec.gov/Archives/edgar/data/1031296/000103129620000045/fe-20200930.htm)
identifies the Energy Harbor owner as the former FirstEnergy entity. The EIA
historical label `FirstEnergy Nuclear Generation Corp` persists for a
**March 25, 2020 Davis-Besse scram**, but it does not imply `FE` exposure.
The owner then was privately held Energy Harbor, with no listed ticker.
Vistra's
[closing announcement](https://www.sec.gov/Archives/edgar/data/1692819/000119312524062246/d763091dex991.htm)
dates its Energy Harbor acquisition to **March 1, 2024**; `VST` applies only
after that date. The 2023 deal announcement did not transfer ownership.

**El Paso Electric:** EPE's
[closing release](https://www.epelectric.com/news/el-paso-electric-announces-closing-of-acquisition-by-the-infrastructure-investments-fund)
and [SEC 8-K](https://www.sec.gov/Archives/edgar/data/31978/000114036120016968/brhc10013833_8k.htm)
say IIF acquired the company on **July 29, 2020** and `EE` stopped NYSE
trading at that day's close. No direct public stock is assigned for its Palo
Verde share after closing. The fund's investment adviser is not an
ownership substitute for a public `JPM` ticker.

**Talen:** The [2016 take-private filing](https://www.sec.gov/Archives/edgar/data/1161976/000119312516786494/d306108d8k.htm)
and [June 23, 2023 trading release](https://ir.talenenergy.com/news-releases/news-release-details/talen-energy-corporation-announces-listing-otc-pink-market)
support no Talen public stock until the new `TLNE` common began OTC trading.
The existing [Susquehanna review](../equity_mapping/other_sites.md) separately
keeps the cooperative 10% share and the 90% Talen share.

## Stable listed-parent candidates during the sample

| EIA owner | Parent ticker | Evidence and limits |
| --- | --- | --- |
| Luminant Generation Company LLC (Comanche Peak) | `VST` | Vistra's [2018 10-K](https://www.sec.gov/Archives/edgar/data/1692819/000169281919000005/vistra-20181231x10k.htm) identifies Comanche Peak and says VST has traded on NYSE since May 2017; its [2023 10-K](https://www.sec.gov/Archives/edgar/data/1692819/000169281924000012/vistra-20231231.htm) identifies Luminant as its competitive generation business. |
| NextEra Energy Point Beach LLC and NextEra Energy Seabrook LLC | `NEE` | NextEra's [2018 10-K](https://www.sec.gov/Archives/edgar/data/37634/000075330819000039/nee-12312018x10k.htm) and [2023 10-K](https://www.sec.gov/Archives/edgar/data/753308/000075330824000008/nee-20231231.htm) show Point Beach sole ownership and Seabrook's 88.23% interest through its Energy Resources business. Other Seabrook owners remain separate. |
| PSEG Nuclear LLC and Public Service Elec & Gas Co | `PEG` | [PSEG's 2017 10-K](https://www.sec.gov/Archives/edgar/data/788784/000078878418000004/pseg201710kq4.htm) and the existing [PJM mapping review](../equity_mapping/exelon_sites.md) support the corporate parent. The EIA Peach Bottom owner label differs from the direct entity in that reviewed historical mapping; do not replace direct-owner rows by name alone. |
| System Energy Resources Inc. (Grand Gulf) | `ETR` | [Entergy's 2023 10-K](https://www.sec.gov/Archives/edgar/data/202584/000006598424000012/etr-20231231.htm) lists System Energy as its wholly owned common-stock subsidiary and `ETR` as its NYSE common share. [System Energy's sales agreement](https://www.sec.gov/Archives/edgar/data/1348952/000006598421000182/etr-20210331.htm) distributes Grand Gulf output and costs to Entergy operating companies; plant share is not issuer earnings exposure. |
| MidAmerican Energy Co (Quad Cities 25%) | `BRK.B` | [Berkshire Hathaway Energy's 2017 10-K](https://www.sec.gov/Archives/edgar/data/75594/000108131618000014/bhe123117form10-k.htm) and existing [PJM review](../equity_mapping/exelon_sites.md) establish an indirect Berkshire chain. The 25% plant share is highly diluted at Berkshire stock level. |

This file supplies dated parent-security **candidates** to the national map.
It does not confirm outage plannedness, earnings sensitivity, price history,
or the first public outage timestamp. Most legal-parent conclusions are based
on filings near the study endpoints; asset-specific transactions above are
explicit date overrides.

## Owner names found in 2018–2023 EIA-860 files

The annual EIA files use additional names that are missing from the 2025
operable-reactor table. The CSV now includes these exact source names. A
reported `eia_owner_name` may describe an operator or old legal entity; its
parent assignment needs the cited corporate chain and the event date.

| Historical EIA name | Dated listed parent or outcome | Evidence |
| --- | --- | --- |
| `Comanche Peak Power Co, LLC` | `VST` throughout 2018–2023 | Vistra's [2018 subsidiary hierarchy](https://www.sec.gov/Archives/edgar/data/1692819/000119312518073855/d529881dex211.htm) lists Comanche Peak Power Company LLC. Its [2018 10-K](https://www.sec.gov/Archives/edgar/data/1692819/000169281919000005/vistra-20181231x10k.htm) gives NYSE `VST` and Comanche Peak nuclear operations. |
| `Electricity de France` | Euronext Paris `EDF` for its 49.99% CENG stake through Aug. 6, 2021; no CENG stake after the sale | [NRC ownership review](https://adamswebsearch2.nrc.gov/webSearch2/main.jsp?AccessionNumber=ML21277A248), [EDF sale release](https://www.edf.fr/en/the-edf-group/dedicated-sections/journalists/all-press-releases/edf-completes-sale-of-its-interest-in-ceng), and [EDF stock documentation](https://www.edf.fr/sites/groupe/files/2024-04/edf-urd-annual-financial-report-2022-en-update.pdf#page=585). |
| `Entergy Nuclear Generation Co` (Pilgrim) | `ETR` until Aug. 26, 2019; private Holtec afterward | Entergy's [2019–2022 filings](https://www.sec.gov/Archives/edgar/data/1427437/000006598423000014/etr-20221231.htm) state Pilgrim's owner-entity sale closed Aug. 26, 2019. Pilgrim stopped power operations May 31, 2019. |
| `Entergy Nuclear Indian Point 2` and `Entergy Nuclear Indian Point 3` | `ETR` until May 28, 2021; private Holtec afterward | Entergy's [completion release](https://www.entergy.com/news/entergy-completes-sale-indian-point-energy-center-holtec-2) names the sale date and the units' earlier shutdowns. |
| `Entergy Nuclear Palisades LLC` | `ETR` until June 28, 2022; private Holtec afterward | Entergy's [completion release](https://www.entergy.com/news/entergy-completes-sale-palisades-power-plant-holtec) and [NRC transfer record](https://adamswebsearch2.nrc.gov/webSearch2/main.jsp?AccessionNumber=ML22179A075) give the closing date. Palisades had shut in May. |
| `Holtec Palisades, LLC` | Private Holtec International from June 28, 2022; no traded ticker through Dec. 17, 2026 | The [NRC's Palisades review](https://adamswebsearch2.nrc.gov/webSearch2/main.jsp?AccessionNumber=ML23087A036) says the license transfer was executed June 28, 2022 to the exact Holtec Palisades entity. [Entergy's closing release](https://www.entergy.com/news/entergy-completes-sale-palisades-power-plant-holtec) calls Holtec International privately held. Holtec Nuclear proposed `HNUC` for a 2026 IPO but [withdrew its registration](https://www.sec.gov/Archives/edgar/data/2104277/000119312526402799/d40440drw.htm) on Sept. 25, 2026; `HNUC` was never a traded proxy. |
| `Exelon Generation Co LLC`, `Exelon Nuclear`, `Exelon Power` | `EXC` before the Feb. 2022 separation; `CEG` for generation assets retained afterward, from its Feb. 2 regular-trading start | [Exelon 2017 10-K](https://www.sec.gov/Archives/edgar/data/1109357/000162828018001324/exc-20171231x10k.htm), [separation filing](https://investors.constellationenergy.com/static-files/e1fa6d18-85c4-407f-9073-82f3cfc82bd2), [CEG 2022 10-K](https://www.sec.gov/Archives/edgar/data/1868275/000186827523000014/ceg-20221231.htm). `Exelon Nuclear` is often EIA's operator label; `Exelon Power` at Salem has an unresolved exact-entity lineage. The asset relationship is supported, but the EIA entity name should not replace the existing direct-owner ledger. [Oyster Creek was sold July 1, 2019](https://www.sec.gov/Archives/edgar/data/1168165/000110935720000053/exc-20191231x10k.htm), before the separation, so it must never be assigned post-spin `CEG` by name alone. |
| `FirstEnergy Nuclear Generation Corp` | `FE` before deconsolidation effective Mar. 31, 2018; no defensible listed parent thereafter, including the Mar. 25, 2020 Davis-Besse scram | FirstEnergy's [April 2018 letter](https://www.sec.gov/Archives/edgar/data/1031296/000103129618000021/ex991investorletter04022018.htm) establishes deconsolidation. The [NRC transfer record](https://adamswebsearch2.nrc.gov/webSearch2/main.jsp?AccessionNumber=ML20136A353#page=7) says the license moved on Feb. 27, 2020 to privately held Energy Harbor Nuclear Generation LLC. The EIA `Corp` suffix differs from NRC and SEC records' `LLC`; treat it as a stale label requiring unit-level matching. |
| `NextEra Energy Duane Arnold LLC` | `NEE` for its 70% stake during the operating 2018–Aug. 2020 period | NextEra's [2018 10-K](https://www.sec.gov/Archives/edgar/data/37634/000075330819000039/nee-12312018x10k.htm) and [2020 10-K](https://www.sec.gov/Archives/edgar/data/37634/000075330821000014/nee-20201231.htm) document the stake and cessation of operations. Post-2020 ownership is not established by this row. |

The close dates above are legal ownership boundaries. At an outage that
occurred on a closing date, the available sources do not always give an
intraday closing time; those exact-date assignments require a transaction
timestamp check. Reactor retirements also make a later corporate owner
irrelevant to an operating-outage strategy.

In the CSV, `valid_from` is inclusive and `valid_to` is exclusive when a
closing or trading date is known. A blank `valid_to` means the later endpoint
has not been researched here. Rows with the same closing date are date-level
approximations; events on that exact day need an intraday check before a
security is assigned. The Feb. 1, 2022 Exelon separation also has a one-day
gap before `CEG` began regular trading on Feb. 2; no `CEG` execution should
be imputed for Feb. 1.
