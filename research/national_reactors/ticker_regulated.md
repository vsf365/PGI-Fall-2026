# Regulated EIA owner-to-ticker research

[`ticker_regulated.csv`](ticker_regulated.csv) lists the EIA owner names assigned
to this research slice, their listed parent candidates, source links, and
evidence windows. `endpoint_supported_2018_2023` means primary 2018 and 2023
annual filings support the same ultimate public parent at both endpoints.
For these rows, `valid_from=2018-01-01` and `valid_to=2024-01-01` delimit
the study window **for research**, with `valid_to` exclusive. They do not
certify every intervening day. Check event-year EIA-860 ownership and
transaction filings before using a row for a dated event. `historical_source_url`
points to the 2018 filing; `source_url` points to the 2023 filing.

These are corporate ownership links, not estimates of an outage's effect on
parent earnings or stock price. The listed parents generally own regulated
utilities, whose costs may be recovered through rates or contracts.

## Vogtle 4 extension: 2024-2025

The separate Georgia Power row for `2024-01-01` through exclusive `2026-01-01`
extends the **SO** parent candidate for the Vogtle 4 research window. The
[August 20, 2025 EIA ownership snapshot](https://www.eia.gov/nuclear/reactors/ownership.php)
assigns Georgia Power a 45.7% direct interest in Vogtle 4. Southern's
[FY2024 Form 10-K, filed February 20, 2025](https://www.sec.gov/Archives/edgar/data/1004155/000009212225000018/so-20241231.htm),
identifies Georgia Power as wholly owned by Southern, Southern common stock as
NYSE **SO**, and a 45.7% Georgia Power stake in Vogtle Units 1-4. Its
[FY2025 Form 10-K, filed February 19, 2026](https://www.sec.gov/Archives/edgar/data/1004155/000009212226000006/so-20251231.htm),
confirms the same relationships at the later endpoint. The FY2025 filing was
published after 2025 events and must not be used as information available to
a trader at those event times. The row is a research candidate, not a measure
of the effect of an outage on SO earnings or stock returns.

## Parent groups with 2018 and 2023 filing evidence

| Parent ticker | EIA owner names | 2018 primary filing | 2023 primary filing |
| --- | --- | --- | --- |
| SO | Alabama Power; Georgia Power | [Southern 2018 10-K](https://www.sec.gov/Archives/edgar/data/66904/000009212219000006/so10-k12312018.htm) | [Southern Company 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/1004155/000009212224000009/so-20231231.htm) |
| PNW | Arizona Public Service | [Pinnacle West 2018 10-K](https://www.sec.gov/Archives/edgar/data/764622/000076462219000019/pnw2018123110-k.htm) | [Pinnacle West 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/764622/000076462224000016/pnw-20231231.htm) |
| DTE | DTE Electric | [DTE 2018 10-K](https://www.sec.gov/Archives/edgar/data/936340/000093634019000086/dteenergy2018123110k.htm) | [DTE 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/936340/000093634024000076/dte-20231231.htm) |
| D | Dominion Energy Nuclear Connecticut; Virginia Power | [Dominion 2018 10-K](https://www.sec.gov/Archives/edgar/data/715957/000119312519057924/d662998d10k.htm) | [Dominion 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/715957/000095017024019110/d-20231231.htm) |
| DUK | Duke Energy Carolinas; Duke Energy Progress | [Duke 2018 10-K](https://www.sec.gov/Archives/edgar/data/1326160/000132616019000057/duk-20181231x10k.htm) | [Duke 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/30371/000132616024000037/duk-20231231.htm) |
| ETR | Entergy Arkansas; Entergy Louisiana | [Entergy 2018 10-K](https://www.sec.gov/Archives/edgar/data/7323/000006598419000082/etr-12312018x10k.htm) | [Entergy 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/7323/000006598424000012/etr-20231231.htm) |
| NEE | Florida Power & Light | [NextEra 2018 10-K](https://www.sec.gov/Archives/edgar/data/37634/000075330819000039/nee-12312018x10k.htm) | [NextEra 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/37634/000075330824000008/nee-20231231.htm) |
| AEP | Indiana Michigan Power | [AEP 2018 10-K](https://www.sec.gov/Archives/edgar/data/4904/000000490419000009/aep10klegal20184q.htm) | [AEP 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/4904/000000490424000020/aep-20231231.htm) |
| XEL | Northern States Power Minnesota | [NSP Minnesota 2018 10-K](https://www.sec.gov/Archives/edgar/data/1123852/000112385219000004/nspm1231201810-k.htm) | [Xcel 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/72903/000007290324000034/xel-20231231.htm) |
| PCG | Pacific Gas & Electric | [PG&E 2018 10-K](https://www.sec.gov/Archives/edgar/data/1004980/000100498019000004/pge-123118x10k.htm) | [PG&E 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/1004980/000100498024000014/pcg-20231231.htm) |
| PNM | Public Service Company of New Mexico | [PNM 2018 10-K](https://www.sec.gov/Archives/edgar/data/81023/000110842619000020/pnm1231201810-k.htm) | [PNM 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/81023/000110842624000008/pnm-20231231.htm) |
| EIX | Southern California Edison | [Edison 2018 10-K](https://www.sec.gov/Archives/edgar/data/92103/000082705219000034/eix-sceq4201810k.htm) | [Edison 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/92103/000082705224000013/eix-20231231x10k.htm) |
| AEE | Union Electric / Ameren Missouri | [Ameren 2018 10-K](https://www.sec.gov/Archives/edgar/data/1002910/000100291019000094/aee201810-k.htm) | [Ameren 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/1002910/000100291024000056/aee-20231231.htm) |

## Changes that need event-date handling

- AEP kept ticker **AEP** but [moved its common-stock listing from NYSE to
  Nasdaq effective October 1, 2020](https://www.sec.gov/Archives/edgar/data/4904/000000490420000069/aep-20200915.htm).
  The regulated-owner research splits its exchange interval on that date;
  the parent ticker and its provisional ownership status are unchanged.
- Evergy Metro was Kansas City Power & Light. Its parent Great Plains Energy
  traded as **GXP** before the June 4, 2018 merger; **EVRG** began trading
  June 5. [2017 Great Plains 10-K](https://www.sec.gov/Archives/edgar/data/54476/000114306818000015/gxp-12312017x10k.htm),
  [merger 8-K](https://www.sec.gov/Archives/edgar/data/1143068/000119312518182966/d454249d8k.htm).
- Dominion Energy South Carolina was South Carolina Electric & Gas, owned by
  SCANA (**SCG**) through 2018. Dominion (**D**) acquired SCANA effective
  January 1, 2019. [2018 transaction announcement](https://www.sec.gov/Archives/edgar/data/754737/000119312518001787/d483957dex991.htm),
  [Dominion closing date](https://www.sec.gov/Archives/edgar/data/715957/000095017023061229/d-ex99_1.htm).
- Green Mountain Power has a deeper Canadian ownership chain. Valener
  (**TSX: VNR**) held an indirect interest in Energir until Noverco acquired
  it September 27, 2019. Enbridge (**ENB**) held a 38.9% indirect Noverco
  interest until [its December 30, 2021 sale to Trencap](https://www.enbridge.com/media-center/news/details?id=123704&lang=en).
  The two 2020 Millstone 3 events retain ENB as an unresolved indirect
  candidate; the 2023 event has no ENB link. [Enbridge's 2019 filing](https://www.sec.gov/Archives/edgar/data/895728/000089572820000009/ei12312019-10kxdocument.htm)
  documents the Noverco stake, but an exact event-date economic exposure
  through Green Mountain's 1.73% Millstone share is not established. See the
  [Vermont regulator](https://npr-brightspot.s3.amazonaws.com/legacy/sites/vpr/files/201909/PUC-Order-Vermont-Utilities-20190920.pdf)
  and [Valener closing notice](https://www.globenewswire.com/news-release/2019/09/27/1921862/0/en/Valener-Announces-Closing-of-Arrangement.html).
- PG&E Corporation (**PCG**) remained NYSE-listed during its 2019–2020
  Chapter 11 case, but the bankruptcy period should be flagged separately
  in any return study. [2019 10-K](https://www.sec.gov/Archives/edgar/data/1004980/000100498020000009/pcg-20191231.htm).

The 2025 EIA owner-name snapshot alone is not proof of ownership or the
listed parent on an earlier date. Before adding any row to `exposures.csv`,
check the annual EIA-860 owner file for the event year and relevant issuer
filings for transactions within that year. Preserve direct owner shares
separately from public-parent rows.
