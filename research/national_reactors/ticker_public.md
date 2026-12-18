# EIA public-power and cooperative owner review

The companion [`ticker_public.csv`](ticker_public.csv) classifies 25
assigned owner names from the EIA August 2025 reactor ownership table plus
three names found in the 2018–2023 EIA-860 owner workbooks. Each row links
to an official utility, government, or cooperative source. These
entities are municipal utilities, public power agencies, electric
cooperatives, public authorities, a state-owned utility, or the federal TVA.
They have **no directly listed common-stock ticker**. This is an owner-level
assessment: a plant with one of these co-owners may also have a separate
investor-owned co-owner that maps to a listed issuer.

The CSV concerns legal owners, not operators or bond issuers. Several public
entities publish investor relations pages for bonds; those securities are not
common-stock tickers for the equity event study. EIA's table is a 2025
snapshot, so its ownership percentages should not be assigned automatically
to 2018–2023 event dates.

## Historical units missing from EIA's 2025 page

The current EIA table is for operable reactors, leaving Duane Arnold, Indian
Point 2 and 3, Oyster Creek, Palisades, Pilgrim 1, and Three Mile Island 1
unmatched in the project's historical NRC status inventory. The official
[EIA-860 annual archive](https://www.eia.gov/electricity/data/eia860/)
contains older generator and owner workbooks. I inspected its
[2018 ZIP](https://www.eia.gov/electricity/data/eia860/archive/xls/eia8602018.zip):
six of the units appear on the `Operable` tab of `3_1_Generator_Y2018.xlsx`;
Oyster Creek appears on `Retired and Canceled`. The workbook's `Ownership`
code must be checked against `4___Owner_Y2018.xlsx`: Duane Arnold is jointly
owned, with 70% NextEra Energy Duane Arnold LLC, 20% Central Iowa Power
Cooperative, and 10% Corn Belt Power Coop in that 2018 file. The other six
show sole ownership in that snapshot, but annual utility names alone do not
establish parent tickers or within-year transfer dates.

Older annual files can fill the missing unit-to-owner records. A complete
event-date equity map still needs the relevant year for each event and
corporate filings for any ownership change between annual surveys.
