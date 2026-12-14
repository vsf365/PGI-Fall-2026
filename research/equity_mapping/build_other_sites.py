"""Build the sourced non-Constellation equity-exposure slice for the pilot trips.

The start of a historical row is a conservative public-evidence bound, not an
asserted acquisition date. Plant percentages are not equity return betas.
"""

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("other_sites.csv")
FIELDS = next(csv.reader((ROOT / "data/manifests/asset_security_exposure_template.csv").open()))
REVIEWED = "2026-12-14T00:00:00Z"

EXC_2017 = "https://www.sec.gov/Archives/edgar/data/1109357/000162828018001324/exc-20171231x10k.htm"
PSEG_2017 = "https://www.sec.gov/Archives/edgar/data/788784/000078878418000004/pseg201710kq4.htm"
SALEM_CONTRACT = "https://www.sec.gov/Archives/edgar/data/1109357/000095013704011290/c90624exv99w1.htm"
CEG_SPIN = "https://investors.constellationenergy.com/static-files/e1fa6d18-85c4-407f-9073-82f3cfc82bd2"
AEP_2018 = "https://www.sec.gov/Archives/edgar/data/4904/000000490419000009/aep10klegal20184q.htm"
ODEC_2021 = "https://www.sec.gov/Archives/edgar/data/885568/000156459022010597/cik885568-10k_20211231.htm"
DOM_2021 = "https://www.sec.gov/Archives/edgar/data/103682/000156459022006589/d-10k_20211231.htm"
SUSQ_ORDER = "https://public-inspection.federalregister.gov/2016-29716.pdf"
TALEN_PRIVATE = "https://www.sec.gov/Archives/edgar/data/1161976/000119312516786494/d306108d8k.htm"
TALEN_OTC = "https://ir.talenenergy.com/news-releases/news-release-details/talen-energy-corporation-announces-listing-otc-pink-market"
TALEN_OTCQX = "https://ir.talenenergy.com/node/7136/html"
TALEN_OTCQX_RELEASE = "https://ir.talenenergy.com/node/7261/pdf"
FE_2018 = "https://www.sec.gov/Archives/edgar/data/1031296/000103129618000021/ex991investorletter04022018.htm"
FE_2018_8K = "https://www.sec.gov/Archives/edgar/data/1031296/000103129618000024/a8-kdated04052018.htm"
NRC_TRANSFER = "https://www.nrc.gov/reading-rm/doc-collections/news/2019/19-061.pdf"
FR_2019_FES = "https://www.govinfo.gov/content/pkg/FR-2019-06-27/pdf/2019-13699.pdf"
FR_TRANSFER = "https://www.govinfo.gov/content/pkg/FR-2020-03-24/html/2020-05691.htm"
EH_EMERGE = "https://www.prnewswire.com/news-releases/firstenergy-solutions-successfully-completes-financial-restructuring-emerges-as-energy-harbor-301012818.html"

FEB_SPIN = "2022-02-01T05:01:00Z"
CEG_TRADE = "2022-02-02T14:30:00Z"
EH_START = "2020-02-28T00:00:00Z"  # after Feb 27 close; no sampled event in transition
TLNE_TRADE = "2023-06-23T13:30:00Z"
TLNE_OTCQX = "2023-07-24T13:30:00Z"

rows = []


def add(docket, site, suffix, **kwargs):
    row = {field: "" for field in FIELDS}
    row.update(exposure_id=f"EQ-{docket}-{suffix}", reactor_id=docket,
               plant_id=f"site:{site}", mapping_method="manual_official_filings",
               review_status="reviewed", last_reviewed_at=REVIEWED)
    row.update(kwargs)
    rows.append(row)


def public(docket, site, suffix, *, entity_id, name, ticker, exchange, security_id,
           share, start, end="", announced, effective, source, source_id, section,
           regulated="merchant", notes=""):
    add(docket, site, suffix, entity_id=entity_id, entity_name=name,
        entity_role="public_parent", issuer_id=entity_id, issuer_name=name,
        security_id=security_id, ticker=ticker, exchange=exchange,
        share_class="Common", security_type="common_stock",
        ownership_pct=share, market_exposure_type="indirect_parent_exposure",
        regulated_or_merchant=regulated, hedge_or_ppa_notes=notes,
        valid_from=start, valid_to=end, announced_at=announced, effective_at=effective,
        source_document_id=source_id, source_url=source,
        source_page_or_section=section, mapping_confidence="confirmed_indirect")


# Salem 2: two co-owners, two investable parents. The EXC-to-CEG break is the
# legal spin date; CEG's security begins at its first regular-way market open.
d, site = "05000311", "salem"
for suffix, entity, name, share, parent, source, source_id, section in (
    ("pseg-owner", "legal:pseg_nuclear", "PSEG Nuclear LLC", 57.41,
     "cik:0000788784", PSEG_2017, "SEC:2017-10K:PSEG", "Item 2, Salem; PSEG Nuclear ownership"),
    ("egc-owner", "legal:exelon_generation", "Exelon Generation Company LLC", 42.59,
     "cik:0001109357", EXC_2017, "SEC:2017-10K:EXC", "Item 2, Salem; Generation ownership"),
):
    add(d, site, suffix, entity_id=entity, entity_name=name,
        entity_role="co_owner", parent_entity_id=parent, ownership_pct=share,
        market_exposure_type="direct_generation", regulated_or_merchant="merchant",
        valid_from="2018-03-01T00:00:00Z",
        valid_to=FEB_SPIN if suffix == "egc-owner" else "",
        announced_at="2018-03-01T00:00:00Z",
        effective_at="2017-12-31T00:00:00Z", source_document_id=source_id,
        source_url=source, source_page_or_section=section,
        mapping_confidence="confirmed_direct",
        hedge_or_ppa_notes="Ownership percentage is plant share, not issuer earnings sensitivity.")
add(d, site, "ceg-owner", entity_id="legal:exelon_generation",
    entity_name="Constellation Energy Generation LLC", entity_role="co_owner",
    parent_entity_id="cik:0001868275", ownership_pct=42.59,
    market_exposure_type="direct_generation", regulated_or_merchant="merchant",
    valid_from=CEG_TRADE, announced_at=CEG_TRADE, effective_at=FEB_SPIN,
    source_document_id="SEC:2022-8K:CEG", source_url=CEG_SPIN,
    source_page_or_section="Item 5.01, Exelon generation separation",
    mapping_confidence="confirmed_direct",
    hedge_or_ppa_notes="Continuing 42.59% Salem interest through generation subsidiary after Exelon separation.")
add(d, site, "pseg-operator", entity_id="legal:pseg_nuclear",
    entity_name="PSEG Nuclear LLC", entity_role="licensed_operator",
    parent_entity_id="cik:0000788784", market_exposure_type="direct_generation",
    regulated_or_merchant="merchant", valid_from="2018-03-01T00:00:00Z",
    announced_at="2018-03-01T00:00:00Z", effective_at="2017-12-31T00:00:00Z",
    source_document_id="SEC:2004:SALEM-COOWNER", source_url=SALEM_CONTRACT,
    source_page_or_section="Recitals, operation and 57.41/42.59 ownership",
    mapping_confidence="confirmed_direct")
public(d, site, "peg", entity_id="cik:0000788784",
       name="Public Service Enterprise Group Incorporated", ticker="PEG", exchange="NYSE",
       security_id="SEC:CIK0000788784:COMMON", share=57.41,
       start="2018-03-01T00:00:00Z", announced="2018-03-01T00:00:00Z",
       effective="2017-12-31T00:00:00Z", source=PSEG_2017,
       source_id="SEC:2017-10K:PSEG", section="Cover; Item 2 Salem; subsidiaries",
       notes="Indirect 57.41% Salem interest through PSEG Nuclear; ZEC/hedges not quantified.")
public(d, site, "exc-nyse", entity_id="cik:0001109357", name="Exelon Corporation",
       ticker="EXC", exchange="NYSE", security_id="SEC:CIK0001109357:COMMON",
       share=42.59, start="2018-03-01T00:00:00Z", end="2019-09-25T13:30:00Z",
       announced="2018-03-01T00:00:00Z", effective="2017-12-31T00:00:00Z",
       source=EXC_2017, source_id="SEC:2017-10K:EXC",
       section="Cover; Item 2 Salem; Generation subsidiary",
       notes="Indirect 42.59% Salem interest; ceases at Constellation legal separation.")
public(d, site, "exc-nasdaq", entity_id="cik:0001109357", name="Exelon Corporation",
       ticker="EXC", exchange="Nasdaq", security_id="SEC:CIK0001109357:COMMON",
       share=42.59, start="2019-09-25T13:30:00Z", end=FEB_SPIN,
       announced="2019-09-14T00:00:00Z", effective="2019-09-25T13:30:00Z",
       source="https://www.sec.gov/Archives/edgar/data/1109357/000162828019011701/exc201909138k.htm",
       source_id="SEC:2019-8K:EXC", section="Item 8.01, Nasdaq transfer Sep. 25, 2019",
       notes="Indirect 42.59% Salem interest; ceases at Constellation legal separation.")
public(d, site, "ceg", entity_id="cik:0001868275", name="Constellation Energy Corporation",
       ticker="CEG", exchange="Nasdaq", security_id="SEC:CIK0001868275:COMMON",
       share=42.59, start=CEG_TRADE, announced=CEG_TRADE, effective=FEB_SPIN,
       source=CEG_SPIN, source_id="SEC:2022-8K:CEG",
       section="Item 5.01, legal separation; cover, common-stock listing",
       notes="42.59% Salem interest via renamed generation subsidiary; first regular trading Feb. 2, 2022.")


# Cook: I&M is the operating subsidiary; AEP is the listed security.
for d in ("05000315", "05000316"):
    site = "donald_c_cook"
    add(d, site, "im-owner-operator", entity_id="legal:indiana_michigan_power",
        entity_name="Indiana Michigan Power Company", entity_role="direct_owner",
        parent_entity_id="cik:0000004904", ownership_pct=100,
        market_exposure_type="regulated_rate_base", regulated_or_merchant="regulated",
        valid_from="2019-02-22T00:00:00Z", announced_at="2019-02-22T00:00:00Z",
        effective_at="2018-12-31T00:00:00Z", source_document_id="SEC:2018-10K:AEP",
        source_url=AEP_2018, source_page_or_section="Item 2 Properties; I&M Cook Units 1 and 2",
        mapping_confidence="confirmed_direct",
        hedge_or_ppa_notes="I&M owns and operates Cook; 100% means no co-owner reported, not 100% AEP revenue exposure.")
    public(d, site, "aep", entity_id="cik:0000004904", name="American Electric Power Company, Inc.",
           ticker="AEP", exchange="Nasdaq", security_id="SEC:CIK0000004904:COMMON",
           share=100, start="2019-02-22T00:00:00Z", announced="2019-02-22T00:00:00Z",
           effective="2018-12-31T00:00:00Z", source=AEP_2018,
           source_id="SEC:2018-10K:AEP", section="Cover; I&M subsidiary; Item 2 Cook",
           regulated="regulated",
           notes="Indirect exposure through regulated I&M; rate recovery and plant materiality unmeasured.")


# North Anna: ODEC's 2021 10-K confirms both owners and the operator before the
# April 2022 event. Dominion's 2021 filing confirms Virginia Power's parent.
d, site = "05000338", "north_anna"
for suffix, entity, name, share, parent, role in (
    ("virginia-owner", "legal:virginia_power", "Virginia Electric and Power Company", 88.4,
     "cik:0000715957", "co_owner"),
    ("odec-owner", "legal:odec", "Old Dominion Electric Cooperative", 11.6,
     "", "co_owner"),
):
    add(d, site, suffix, entity_id=entity, entity_name=name, entity_role=role,
        parent_entity_id=parent, ownership_pct=share,
        market_exposure_type="regulated_rate_base", regulated_or_merchant="regulated",
        valid_from="2022-03-17T00:00:00Z", announced_at="2022-03-17T00:00:00Z",
        effective_at="2021-12-31T00:00:00Z", source_document_id="SEC:2021-10K:ODEC",
        source_url=ODEC_2021, source_page_or_section="Item 1 Power Supply Resources; North Anna; Note 4",
        mapping_confidence="confirmed_direct",
        hedge_or_ppa_notes="ODEC receives 11.6% of power; Dominion parent applies only to Virginia Power's 88.4%." if entity == "legal:odec" else "Virginia Power operates and owns balance of plant.")
add(d, site, "virginia-operator", entity_id="legal:virginia_power",
    entity_name="Virginia Electric and Power Company", entity_role="licensed_operator",
    parent_entity_id="cik:0000715957", market_exposure_type="regulated_rate_base",
    regulated_or_merchant="regulated", valid_from="2022-03-17T00:00:00Z",
    announced_at="2022-03-17T00:00:00Z", effective_at="2021-12-31T00:00:00Z",
    source_document_id="SEC:2021-10K:ODEC", source_url=ODEC_2021,
    source_page_or_section="Item 1, North Anna operator and fuel procurement",
    mapping_confidence="confirmed_direct")
public(d, site, "dominion", entity_id="cik:0000715957", name="Dominion Energy, Inc.",
       ticker="D", exchange="NYSE", security_id="SEC:CIK0000715957:COMMON",
       share=88.4, start="2022-02-25T00:00:00Z", announced="2022-02-25T00:00:00Z",
       effective="2021-12-31T00:00:00Z", source=DOM_2021,
       source_id="SEC:2021-10K:DOMINION", section="Cover; Virginia Power registrant; jointly owned plants",
       regulated="regulated", notes="Indirect Virginia Power interest only; ODEC's 11.6% is cooperative-owned.")


# Susquehanna: the 2016 NRC order is contemporaneous evidence for operator and
# both direct shares. Talen had no listed common stock after its 2016 take-private
# until TLNE began OTC trading June 23, 2023.
for d in ("05000387", "05000388"):
    site = "susquehanna"
    for suffix, entity, name, share, parent in (
        ("talen-owner", "legal:susquehanna_nuclear", "Susquehanna Nuclear LLC", 90,
         "legal:talen_energy"),
        ("allegheny-owner", "legal:allegheny_electric", "Allegheny Electric Cooperative, Inc.", 10, ""),
    ):
        add(d, site, suffix, entity_id=entity, entity_name=name,
            entity_role="co_owner", parent_entity_id=parent, ownership_pct=share,
            market_exposure_type="direct_generation", regulated_or_merchant="merchant" if share == 90 else "cooperative",
            valid_from="2018-01-01T00:00:00Z", announced_at="2016-12-13T00:00:00Z",
            effective_at="2016-12-06T00:00:00Z", source_document_id="NRC:2016-29716",
            source_url=SUSQ_ORDER, source_page_or_section="Federal Register Dec. 12, 2016, pp. 89514-89516; 90/10 and sole operator",
            mapping_confidence="confirmed_direct")
    add(d, site, "talen-operator", entity_id="legal:susquehanna_nuclear",
        entity_name="Susquehanna Nuclear LLC", entity_role="licensed_operator",
        parent_entity_id="legal:talen_energy", market_exposure_type="direct_generation",
        regulated_or_merchant="merchant", valid_from="2018-01-01T00:00:00Z",
        announced_at="2016-12-13T00:00:00Z", effective_at="2016-12-06T00:00:00Z",
        source_document_id="NRC:2016-29716", source_url=SUSQ_ORDER,
        source_page_or_section="Federal Register Dec. 12, 2016, sole licensed operator",
        mapping_confidence="confirmed_direct")
    add(d, site, "talen-private", entity_id="legal:talen_energy",
        entity_name="Talen Energy Corporation (post-2016 take-private)",
        entity_role="private_parent", market_exposure_type="indirect_parent_exposure",
        regulated_or_merchant="merchant", valid_from="2018-01-01T00:00:00Z",
        valid_to=TLNE_TRADE, announced_at="2016-12-07T00:00:00Z",
        effective_at="2016-12-06T00:00:00Z", source_document_id="SEC:2016-8K:TALEN",
        source_url=TALEN_PRIVATE, source_page_or_section="Item 2.01, take-private completed Dec. 6, 2016",
        mapping_confidence="no_public_security",
        hedge_or_ppa_notes="Talen common stock ceased trading in 2016; no listed Talen security for 2021-22 trips.")
    public(d, site, "tlne-pink", entity_id="cik:0001622536", name="Talen Energy Corporation",
           ticker="TLNE", exchange="OTC Pink", security_id="SEC:CIK0001622536:2023COMMON",
           share=90, start=TLNE_TRADE, end=TLNE_OTCQX, announced="2023-06-23T12:00:00Z",
           effective=TLNE_TRADE, source=TALEN_OTC, source_id="TALEN:2023-06-23:OTC",
           section="June 23, 2023 release, first OTC Pink trade at market open",
           notes="90% indirect Susquehanna interest; new post-bankruptcy common stock, not old TLN shares.")
    public(d, site, "tlne-otcqx", entity_id="cik:0001622536", name="Talen Energy Corporation",
           ticker="TLNE", exchange="OTCQX", security_id="SEC:CIK0001622536:2023COMMON",
           share=90, start=TLNE_OTCQX, announced=TLNE_OTCQX,
           effective=TLNE_OTCQX, source=TALEN_OTCQX_RELEASE,
           source_id="TALEN:2023:MARKET-PRICES",
           section="July 21, 2023 release; OTCQX open July 24, 2023",
           notes="OTCQX TLNE at Nov. 2023 event; Nasdaq TLN began only in July 2024.")


# Bankruptcy plants: FE's remaining legal chain in 2018-20 does not establish
# ordinary investable FE operating equity after deconsolidation. Record explicit
# no-public-security rows rather than backfilling FE or future acquirer VST.
for d, site in (
    ("05000334", "beaver_valley"), ("05000412", "beaver_valley"),
    ("05000346", "davis_besse"), ("05000440", "perry"),
):
    add(d, site, "fes-unlisted", entity_id="legal:firstenergy_solutions",
        entity_name="FirstEnergy Solutions Corp. (Chapter 11)",
        entity_role="merchant_generator_parent", market_exposure_type="none_or_unclear",
        regulated_or_merchant="merchant", valid_from="2018-04-03T00:00:00Z",
        valid_to=EH_START, announced_at="2018-04-03T00:00:00Z",
        effective_at="2018-03-31T00:00:00Z", source_document_id="SEC:2018-04-02:FE-LETTER",
        source_url=FE_2018, source_page_or_section="Bankruptcy and deconsolidation, as of Mar. 31, 2018",
        mapping_confidence="no_public_security",
        hedge_or_ppa_notes="FE remained legal indirect owner but deconsolidated FES/FENOC; do not treat FE as ordinary plant-equity exposure.")
    add(d, site, "fengen-owner", entity_id="legal:firstenergy_nuclear_generation",
        entity_name="FirstEnergy Nuclear Generation LLC", entity_role="direct_owner",
        parent_entity_id="legal:firstenergy_solutions", ownership_pct=100,
        market_exposure_type="direct_generation", regulated_or_merchant="merchant",
        valid_from="2019-06-28T00:00:00Z", valid_to=EH_START,
        announced_at="2019-06-28T00:00:00Z", effective_at="2019-06-27T00:00:00Z",
        source_document_id="FR:2019-13699", source_url=FR_2019_FES,
        source_page_or_section="Federal Register June 27, 2019, p. 30776, section II: FENGen sole owner",
        mapping_confidence="confirmed_direct",
        hedge_or_ppa_notes="Conservative public-evidence start before 2019 pilot trips; FE legal parent but debtor deconsolidated.")
    add(d, site, "fenoc-operator", entity_id="legal:fenoc",
        entity_name="FirstEnergy Nuclear Operating Company", entity_role="licensed_operator",
        parent_entity_id="cik:0001031296",
        market_exposure_type="direct_generation", regulated_or_merchant="merchant",
        valid_from="2018-04-06T00:00:00Z", valid_to=EH_START,
        announced_at="2018-04-06T00:00:00Z", effective_at="2018-03-31T00:00:00Z",
        source_document_id="SEC:2018-04-05:FE-8K", source_url=FE_2018_8K,
        source_page_or_section="Items 1.01 and 8.01; FENOC Chapter 11",
        mapping_confidence="confirmed_direct",
        hedge_or_ppa_notes="FENOC was separately FE-owned and deconsolidated; this is operator lineage, not FE tradeable plant equity.")
    add(d, site, "eh-unlisted", entity_id="legal:energy_harbor",
        entity_name="Energy Harbor Corp.", entity_role="private_parent",
        market_exposure_type="none_or_unclear", regulated_or_merchant="merchant",
        valid_from=EH_START, valid_to="2024-03-01T00:00:00Z",
        announced_at=EH_START, effective_at="2020-02-27T00:00:00Z",
        source_document_id="EH:2020-02-27:EMERGENCE", source_url=EH_EMERGE,
        source_page_or_section="Feb. 27, 2020 restructuring completion; independent company",
        mapping_confidence="no_public_security",
        hedge_or_ppa_notes="Independent unlisted company; VST acquisition closed only Mar. 1, 2024.")
    add(d, site, "ehng-owner", entity_id="legal:energy_harbor_nuclear_generation",
        entity_name="Energy Harbor Nuclear Generation LLC", entity_role="direct_owner",
        parent_entity_id="legal:energy_harbor", ownership_pct=100,
        market_exposure_type="direct_generation", regulated_or_merchant="merchant",
        valid_from=EH_START, announced_at="2020-03-25T00:00:00Z",
        effective_at="2020-02-27T00:00:00Z", source_document_id="FR:2020-05691",
        source_url=FR_TRANSFER, source_page_or_section="Facility license transfer table; issued Feb. 27, 2020",
        mapping_confidence="confirmed_direct")
    add(d, site, "ehn-operator", entity_id="legal:energy_harbor_nuclear",
        entity_name="Energy Harbor Nuclear Corp.", entity_role="licensed_operator",
        parent_entity_id="legal:energy_harbor",
        market_exposure_type="direct_generation", regulated_or_merchant="merchant",
        valid_from=EH_START, announced_at="2020-03-25T00:00:00Z",
        effective_at="2020-02-27T00:00:00Z", source_document_id="FR:2020-05691",
        source_url=FR_TRANSFER, source_page_or_section="Facility license transfer table; issued Feb. 27, 2020",
        mapping_confidence="confirmed_direct")


with OUT.open("w", newline="", encoding="utf-8") as stream:
    writer = csv.DictWriter(stream, FIELDS)
    writer.writeheader()
    writer.writerows(rows)
print(f"Wrote {len(rows)} rows to {OUT}")
