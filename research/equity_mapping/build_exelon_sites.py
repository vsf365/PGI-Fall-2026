"""Build the sourced 2018-2023 Exelon/Constellation reactor-exposure slice.

The early start is a conservative research coverage boundary, not an acquisition
date. The rows deliberately leave issuer-level earnings sensitivity blank.
"""

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("exelon_sites.csv")
FIELDS = next(csv.reader((ROOT / "data/manifests/asset_security_exposure_template.csv").open()))

EARLY = "2018-03-01T00:00:00Z"
EDF_EXIT = "2021-08-10T00:00:00Z"  # conservative bound after Aug 6 close / Aug 9 release
SPIN = "2022-02-01T05:01:00Z"  # Feb 1 at 12:01 a.m. Eastern
CEG_TRADE = "2022-02-02T14:30:00Z"  # Feb 2 at 9:30 a.m. Eastern
EXC_NASDAQ = "2019-09-25T13:30:00Z"  # market open at 9:30 a.m. Eastern
REVIEWED = "2026-12-14T03:22:00Z"

SRC_EXC_2017 = "https://www.sec.gov/Archives/edgar/data/1109357/000162828018001324/exc-20171231x10k.htm"
SRC_NRC_2021 = "https://adamswebsearch2.nrc.gov/webSearch2/main.jsp?AccessionNumber=ML21277A192"
SRC_NRC_EVAL = "https://adamswebsearch2.nrc.gov/webSearch2/main.jsp?AccessionNumber=ML21277A248"
SRC_EXC_NASDAQ = "https://www.sec.gov/Archives/edgar/data/1109357/000162828019011701/exc201909138k.htm"
SRC_SPIN = "https://investors.constellationenergy.com/static-files/e1fa6d18-85c4-407f-9073-82f3cfc82bd2"
SRC_CEG_2023 = "https://www.sec.gov/Archives/edgar/data/1168165/000186827524000014/ceg-20231231.htm"
SRC_PSEG_2017 = "https://www.sec.gov/Archives/edgar/data/788784/000078878418000004/pseg201710kq4.htm"
SRC_BHE_2017 = "https://www.sec.gov/Archives/edgar/data/75594/000108131618000014/bhe123117form10-k.htm"
SRC_BRK_2017 = "https://www.sec.gov/Archives/edgar/data/1067983/000119312518057033/d437858d10k.htm"

REACTORS = [
    ("05000237", "site:dresden", "Dresden Unit 2", 100),
    ("05000249", "site:dresden", "Dresden Unit 3", 100),
    ("05000254", "site:quad_cities", "Quad Cities Unit 1", 75),
    ("05000265", "site:quad_cities", "Quad Cities Unit 2", 75),
    ("05000277", "site:peach_bottom", "Peach Bottom Unit 2", 50),
    ("05000278", "site:peach_bottom", "Peach Bottom Unit 3", 50),
    ("05000318", "site:calvert_cliffs", "Calvert Cliffs Unit 2", 100),
    ("05000352", "site:limerick", "Limerick Unit 1", 100),
    ("05000374", "site:lasalle", "LaSalle Unit 2", 100),
    ("05000456", "site:braidwood", "Braidwood Unit 1", 100),
]

rows = []


def add(docket, site, suffix, **kwargs):
    row = {field: "" for field in FIELDS}
    row.update(exposure_id=f"EQ-{docket}-{suffix}", reactor_id=docket, plant_id=site,
               mapping_method="manual_official_filings", review_status="reviewed",
               last_reviewed_at=REVIEWED)
    row.update(kwargs)
    rows.append(row)


def parent(docket, site, suffix, *, entity_id, name, ticker, exchange, security_id,
           start, end, announced, effective, source, section, note, confidence="confirmed_indirect"):
    add(docket, site, suffix, entity_id=entity_id, entity_name=name,
        entity_role="public_parent", issuer_id=entity_id, issuer_name=name,
        security_id=security_id, ticker=ticker, exchange=exchange,
        share_class="Common" if ticker != "BRK.B" else "Class B",
        security_type="common_stock", market_exposure_type="indirect_parent_exposure",
        hedge_or_ppa_notes=note, valid_from=start, valid_to=end,
        announced_at=announced, effective_at=effective,
        source_document_id="SEC:2017-10K" if source == SRC_EXC_2017 else
                           "SEC:2019-8K" if source == SRC_EXC_NASDAQ else
                           "SEC:2022-8K" if source == SRC_SPIN else
                           "SEC:2017-10K:PSEG" if source == SRC_PSEG_2017 else
                           "SEC:2017-10K:BRK",
        source_url=source, source_page_or_section=section,
        mapping_confidence=confidence)


for docket, site, label, egc_share in REACTORS:
    is_calvert = site == "site:calvert_cliffs"
    direct_entity = "legal:calvert_cliffs_npp_llc" if is_calvert else "legal:exelon_generation"
    direct_name = "Calvert Cliffs Nuclear Power Plant, LLC" if is_calvert else "Exelon Generation Company, LLC"
    first = EDF_EXIT if is_calvert else EARLY
    source = SRC_NRC_EVAL if is_calvert else SRC_EXC_2017
    section = "Section 2, pp. 4-5; CENG acquisition" if is_calvert else "Item 2 Properties, Nuclear Facilities"
    add(docket, site, "direct-exc", entity_id=direct_entity, entity_name=direct_name,
        entity_role="direct_owner" if egc_share == 100 else "co_owner",
        parent_entity_id="legal:constellation_nuclear_power_plants" if is_calvert else "cik:0001109357",
        ownership_pct=egc_share, market_exposure_type="direct_generation",
        regulated_or_merchant="merchant", valid_from=first, valid_to=SPIN,
        announced_at=first, effective_at=first,
        source_document_id="NRC:ML21277A248" if is_calvert else "SEC:2017-10K:EXC",
        source_url=source, source_page_or_section=section,
        mapping_confidence="confirmed_direct",
        hedge_or_ppa_notes="Calvert LLC is 100% indirectly Exelon-owned after EDF sale; CENG is intermediate parent."
                           if is_calvert else "Owner share is plant ownership, not issuer earnings sensitivity.")
    if not is_calvert:
        add(docket, site, "direct-ceg", entity_id=direct_entity,
            entity_name="Constellation Energy Generation, LLC",
            entity_role="direct_owner" if egc_share == 100 else "co_owner",
            parent_entity_id="cik:0001868275", ownership_pct=egc_share,
            market_exposure_type="direct_generation", regulated_or_merchant="merchant",
            valid_from=SPIN, announced_at=CEG_TRADE, effective_at=SPIN,
            source_document_id="NRC:ML21277A192", source_url=SRC_NRC_2021,
            source_page_or_section="Order I, pp. 2-4; II p. 5 (continuing owner, renamed)",
            mapping_confidence="confirmed_direct",
            hedge_or_ppa_notes="Same legal generation company continues after spin; renamed.")
    else:
        add(docket, site, "direct-ceg", entity_id=direct_entity,
            entity_name=direct_name, entity_role="direct_owner",
            parent_entity_id="legal:constellation_nuclear_power_plants", ownership_pct=100,
            market_exposure_type="direct_generation", regulated_or_merchant="merchant",
            valid_from=SPIN, announced_at=CEG_TRADE, effective_at=SPIN,
            source_document_id="NRC:ML21277A192", source_url=SRC_NRC_2021,
            source_page_or_section="Order I p. 2; II p. 5 (continuing Calvert LLC)",
            mapping_confidence="confirmed_direct",
            hedge_or_ppa_notes="Calvert LLC remains direct owner via CENG; CENG passes from EXC to CEG.")
    # EXC stayed listed after the spin, but it no longer owned this generation business.
    for suffix, exchange, start, end, src, sec in (
        ("exc-nyse", "NYSE", first, min(SPIN, EXC_NASDAQ), SRC_EXC_2017, "Cover; Item 2; Item 5"),
        ("exc-nasdaq", "Nasdaq", max(first, EXC_NASDAQ), SPIN,
         SRC_EXC_NASDAQ, "Item 8.01, exchange transfer effective Sep. 25, 2019"),
    ):
        if start < end:
            parent(docket, site, suffix, entity_id="cik:0001109357", name="Exelon Corporation",
                   ticker="EXC", exchange=exchange, security_id="SEC:CIK0001109357:COMMON",
                   start=start, end=end, announced=EARLY if exchange == "NYSE" else "2019-09-14T00:00:00Z",
                   effective=start, source=src, section=sec,
                   note=f"Indirect exposure through generation subsidiaries; plant share {egc_share}%; no issuer earnings sensitivity calculated.")
    parent(docket, site, "ceg-nasdaq", entity_id="cik:0001868275",
           name="Constellation Energy Corporation", ticker="CEG", exchange="Nasdaq",
           security_id="SEC:CIK0001868275:COMMON", start=CEG_TRADE, end="",
           announced=CEG_TRADE, effective=SPIN, source=SRC_SPIN,
           section="Items 1.01 and 5.01; Nasdaq cover page",
           note=f"Indirect exposure through generation subsidiaries; plant share {egc_share}%; CEG first regular trading Feb. 2, 2022.")

    if is_calvert:
        for suffix, entity_id, name, next_parent in (
            ("cnpp", "legal:constellation_nuclear_power_plants", "Constellation Nuclear Power Plants, LLC", "legal:ceng"),
            ("ceng", "legal:ceng", "Constellation Energy Nuclear Group, LLC", "legal:exelon_generation"),
        ):
            add(docket, site, suffix, entity_id=entity_id, entity_name=name,
                entity_role="private_parent", parent_entity_id=next_parent,
                market_exposure_type="indirect_parent_exposure", valid_from=EDF_EXIT,
                announced_at=EDF_EXIT, effective_at=EDF_EXIT,
                source_document_id="NRC:ML21277A248", source_url=SRC_NRC_EVAL,
                source_page_or_section="Section 2 pp. 5, 12-13, CENG and Calvert LLC chain",
                mapping_confidence="confirmed_indirect",
                hedge_or_ppa_notes="CENG became 100% Exelon Generation-owned on Aug. 6, 2021.")
        for suffix, name, next_parent, start, end in (
            ("egc-exc", "Exelon Generation Company, LLC", "cik:0001109357", EDF_EXIT, SPIN),
            ("egc-ceg", "Constellation Energy Generation, LLC", "cik:0001868275", SPIN, ""),
        ):
            add(docket, site, suffix, entity_id="legal:exelon_generation", entity_name=name,
                entity_role="merchant_generator_parent", parent_entity_id=next_parent,
                market_exposure_type="indirect_parent_exposure", valid_from=start, valid_to=end,
                announced_at=start if start == EDF_EXIT else CEG_TRADE, effective_at=start,
                source_document_id="NRC:ML21277A248", source_url=SRC_NRC_EVAL,
                source_page_or_section="Section 2 pp. 5, 12-13; spin transaction",
                mapping_confidence="confirmed_indirect",
                hedge_or_ppa_notes="EGC owned CENG 100% after EDF exit; legal generation company continued after spin.")

    if site == "site:peach_bottom":
        add(docket, site, "pseg-direct", entity_id="legal:pseg_nuclear_llc",
            entity_name="PSEG Nuclear, LLC", entity_role="co_owner",
            parent_entity_id="legal:pseg_power_llc", ownership_pct=50,
            market_exposure_type="direct_generation", regulated_or_merchant="merchant",
            valid_from=EARLY, announced_at=EARLY, effective_at=EARLY,
            source_document_id="SEC:2017-10K:PSEG", source_url=SRC_PSEG_2017,
            source_page_or_section="Item 2 Properties, Peach Bottom 2 & 3; Item 8 subsidiaries",
            mapping_confidence="confirmed_direct",
            hedge_or_ppa_notes="PSEG Nuclear is non-operating 50% co-owner; Exelon/Constellation operates the units.")
        add(docket, site, "pseg-power", entity_id="legal:pseg_power_llc",
            entity_name="PSEG Power, LLC", entity_role="merchant_generator_parent",
            parent_entity_id="cik:0000788784", market_exposure_type="indirect_parent_exposure",
            valid_from=EARLY, announced_at=EARLY, effective_at=EARLY,
            source_document_id="SEC:2017-10K:PSEG", source_url=SRC_PSEG_2017,
            source_page_or_section="Business organization; Item 2 Properties",
            mapping_confidence="confirmed_indirect",
            hedge_or_ppa_notes="PSEG Power is the wholesale-generation parent of PSEG Nuclear.")
        parent(docket, site, "peg-nyse", entity_id="cik:0000788784",
               name="Public Service Enterprise Group Incorporated", ticker="PEG",
               exchange="NYSE", security_id="SEC:CIK0000788784:COMMON",
               start=EARLY, end="", announced=EARLY, effective=EARLY,
               source=SRC_PSEG_2017, section="Cover; Item 2 Properties",
               note="Indirect 50% plant share via PSEG Nuclear; no issuer earnings sensitivity calculated.")

    if site == "site:quad_cities":
        add(docket, site, "midamerican-direct", entity_id="legal:midamerican_energy",
            entity_name="MidAmerican Energy Company", entity_role="co_owner",
            parent_entity_id="legal:mhc_inc", ownership_pct=25,
            market_exposure_type="direct_generation", regulated_or_merchant="regulated",
            valid_from=EARLY, announced_at=EARLY, effective_at=EARLY,
            source_document_id="SEC:2017-10K:BHE", source_url=SRC_BHE_2017,
            source_page_or_section="Item 1 p. 13, Quad Cities; cover, company chain",
            mapping_confidence="confirmed_direct",
            hedge_or_ppa_notes="25% non-operating owner; Constellation/Exelon is 75% operator.")
        for suffix, entity_id, name, next_parent in (
            ("mhc", "legal:mhc_inc", "MHC Inc.", "legal:midamerican_funding"),
            ("funding", "legal:midamerican_funding", "MidAmerican Funding, LLC", "legal:bhe"),
            ("bhe", "legal:bhe", "Berkshire Hathaway Energy Company", "cik:0001067983"),
        ):
            add(docket, site, suffix, entity_id=entity_id, entity_name=name,
                entity_role="private_parent", parent_entity_id=next_parent,
                market_exposure_type="indirect_parent_exposure", valid_from=EARLY,
                announced_at=EARLY, effective_at=EARLY,
                source_document_id="SEC:2017-10K:BHE", source_url=SRC_BHE_2017,
                source_page_or_section="Cover ownership chain; Item 1 p. 13; Item 8 BHE ownership",
                mapping_confidence="confirmed_indirect",
                hedge_or_ppa_notes="Intermediate parent only; BHE was 90.2% Berkshire-owned as of Feb. 16, 2018.")
        parent(docket, site, "brkb-nyse", entity_id="cik:0001067983",
               name="Berkshire Hathaway Inc.", ticker="BRK.B", exchange="NYSE",
               security_id="SEC:CIK0001067983:CLASS_B", start=EARLY, end="",
               announced=EARLY, effective=EARLY, source=SRC_BRK_2017,
               section="Cover; Item 5, Class B security",
               note="Highly diluted indirect exposure: MidAmerican owns 25% of Quad Cities; MHC -> MidAmerican Funding -> BHE -> Berkshire. BHE itself had minority outside shareholders. Do not equate BRK's share with 25%.")

with OUT.open("w", newline="", encoding="utf-8") as stream:
    writer = csv.DictWriter(stream, FIELDS)
    writer.writeheader()
    writer.writerows(rows)
print(f"Wrote {len(rows)} rows to {OUT}")
