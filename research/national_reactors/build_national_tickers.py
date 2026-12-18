"""Attach sourced parent-stock candidates to national NRC scram candidates.

This broad research map does not replace the 40-event reviewed PJM equity map.
Some parent links are only supported at annual filing endpoints.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "research/national_reactors"
CURATED = ROOT / "data/curated/national-reactors"
PJM_MAPPING = ROOT / "data/curated/equity-mapping/event_coverage.csv"
SOUTH_TEXAS_TRANSFER = "https://www.sec.gov/Archives/edgar/data/1013871/000110465923113388/tm2329536d1_8k.htm"


def read_research() -> pd.DataFrame:
    regulated = pd.read_csv(RESEARCH / "ticker_regulated.csv", keep_default_na=False)
    regulated = regulated.rename(columns={"review_status": "research_status"})
    regulated["research_group"] = "regulated"
    regulated["asset_scope"] = ""
    if "exchange" not in regulated.columns:
        regulated["exchange"] = ""
    merchant = pd.read_csv(RESEARCH / "ticker_merchant.csv", keep_default_na=False)
    merchant = merchant.rename(columns={"mapping_status": "research_status"})
    merchant["research_group"] = "merchant"
    merchant["historical_source_url"] = ""
    public = pd.read_csv(RESEARCH / "ticker_public.csv", keep_default_na=False)
    public = public.rename(columns={
        "eia_owner_name": "owner_name", "common_stock_ticker": "ticker",
        "assessment": "research_status",
    })
    public["parent_name"] = ""
    public["valid_from"] = ""
    public["valid_to"] = ""
    public["historical_source_url"] = ""
    public["asset_scope"] = ""
    public["exchange"] = ""
    public["research_group"] = "public_cooperative"
    columns = ["owner_name", "parent_name", "ticker", "exchange", "valid_from",
               "valid_to", "research_status", "research_group", "asset_scope",
               "source_url", "historical_source_url", "notes"]
    research = pd.concat([regulated[columns], merchant[columns], public[columns]], ignore_index=True)
    if research.owner_name.eq("").any() or research.source_url.eq("").any():
        raise ValueError("Owner ticker research lacks owner name or source")
    if research.duplicated(columns).any():
        raise ValueError("Duplicate owner ticker research row")
    return research


def applies(research: pd.Series, event_date: str) -> bool:
    return (not research.valid_from or research.valid_from <= event_date) and (
        not research.valid_to or event_date < research.valid_to
    )


def ticker_status(research: pd.Series) -> str:
    status = research.research_status
    if status == "no_direct_listed_common_equity":
        return "no_direct_listed_common_equity"
    if status in {"supported_no_listed_parent", "supported_private", "supported_private_after_transfer"}:
        return "no_listed_parent_on_event_date"
    if status in {"complex_indirect_candidate", "asset_continues_owner_name_unverified"}:
        return "indirect_or_entity_lineage_unresolved"
    if status.startswith("endpoint_supported_"):
        return "endpoint_supported_requires_event_review"
    if status == "stale_eia_owner_row":
        return "historical_owner_row_superseded"
    if research.ticker:
        return "dated_parent_security_supported"
    return "unresolved"


def build_status_unit_directory(research: pd.DataFrame) -> pd.DataFrame:
    """Show owner shares and researched ticker histories for all NRC names.

    This directory uses the latest available owner snapshot per unit. Its
    ticker symbols are historical candidates, not an as-of-date assignment.
    """
    annual = pd.read_csv(CURATED / "eia860_historical_nuclear_owners.csv", keep_default_na=False)
    latest_year = annual.groupby("nrc_status_unit_name").survey_year.transform("max")
    latest = annual.loc[annual.survey_year.eq(latest_year)].copy()
    latest["owner_source_vintage"] = latest.survey_year.astype(str)
    latest["owner_source_type"] = "annual_eia860"
    latest = latest.rename(columns={"eia_owner_name": "owner_name"})
    # If a future EIA vintage regresses to the stale 2025 web-page owner,
    # retain the SEC's date-specific South Texas closing evidence.
    south_texas = latest.eia_plant_code.eq(6251) & latest.owner_name.eq("NRG Texas Power LLC")
    latest.loc[south_texas, "owner_name"] = "Constellation South Texas LLC"
    latest.loc[south_texas, "ownership_method"] = "sec_dated_transfer_override"
    latest.loc[south_texas, "source_url"] = SOUTH_TEXAS_TRANSFER
    if int(south_texas.sum()) not in (0, 2):
        raise ValueError("Unexpected South Texas 2023 NRG owner-row count")
    if int(latest.loc[latest.eia_plant_code.eq(6251) & latest.owner_name.eq("Constellation Nuclear")].shape[0]) != 2:
        raise ValueError("Expected two South Texas 2023 Constellation owner rows")
    river = latest.loc[latest.nrc_status_unit_name.eq("River Bend Station 1")].copy()
    river["nrc_status_unit_name"] = "River Bend 1"
    river["owner_source_type"] = "nrc_name_alias_to_annual_eia860"
    latest = pd.concat([latest, river], ignore_index=True)

    current = pd.read_csv(CURATED / "eia_ownership_snapshot.csv", keep_default_na=False)
    vogtle4 = current.loc[
        current.eia_plant_name.eq("Vogtle") & current.eia_generator_id.eq(4)
    ].copy()
    if vogtle4.empty:
        raise ValueError("No EIA Vogtle 4 fallback ownership rows")
    vogtle4 = vogtle4.rename(columns={"eia_plant_name": "eia_plant_name", "owner_name": "owner_name"})
    vogtle4["nrc_status_unit_name"] = "Vogtle 4"
    vogtle4["survey_year"] = 2025
    vogtle4["eia_plant_code"] = 649
    vogtle4["eia_operator_name"] = vogtle4.operator_name
    vogtle4["ownership_method"] = "eia_2025_operable_table_fallback"
    vogtle4["owner_source_vintage"] = "2025-08-20"
    vogtle4["owner_source_type"] = "later_eia_table_for_2023_zero_power_unit"
    latest = pd.concat([latest, vogtle4[latest.columns]], ignore_index=True)

    status_names = set(pd.read_csv(CURATED / "status_unit_inventory.csv").unit_name)
    if set(latest.nrc_status_unit_name) != status_names:
        raise ValueError("Latest owner directory does not cover every NRC status name")
    totals = latest.groupby("nrc_status_unit_name").ownership_pct.sum()
    if not totals.between(99.95, 100.05).all():
        raise ValueError("Latest owner directory shares do not sum to 100")
    ticker_candidates = []
    statuses = []
    for owner_name, vintage in zip(latest.owner_name, latest.owner_source_vintage):
        candidate = research.loc[research.owner_name.eq(owner_name)]
        if owner_name == "Constellation Nuclear":
            candidate = candidate.loc[candidate.research_status.ne("historical_coowner")]
        as_of = f"{vintage}-12-31" if len(vintage) == 4 else vintage
        candidate = candidate.loc[[applies(row, as_of) for _, row in candidate.iterrows()]]
        ticker_candidates.append(";".join(sorted(set(candidate.ticker) - {""})))
        statuses.append(";".join(sorted(set(candidate.research_status) - {""})))
    latest["ticker_at_owner_snapshot_candidate"] = ticker_candidates
    latest["research_statuses"] = statuses
    latest["ticker_is_event_date_mapping"] = False
    columns = ["nrc_status_unit_name", "eia_plant_code", "eia_plant_name",
               "eia_generator_id", "owner_name", "ownership_pct", "owner_source_type",
               "owner_source_vintage", "ownership_method", "source_url",
               "ticker_at_owner_snapshot_candidate", "research_statuses",
               "ticker_is_event_date_mapping"]
    directory = latest[columns].sort_values(["nrc_status_unit_name", "owner_name"])
    directory.to_csv(CURATED / "nrc_status_unit_ticker_directory.csv", index=False)
    return directory


def main() -> None:
    research = read_research()
    research.to_csv(CURATED / "owner_ticker_research.csv", index=False)
    event_owners = pd.read_csv(
        CURATED / "scram_event_eia860_owner_candidates.csv", dtype={"docket": str},
        keep_default_na=False,
    )
    current_names = set(pd.read_csv(CURATED / "eia_ownership_snapshot.csv").owner_name)
    event_names = set(event_owners.eia_owner_name)
    covered = set(research.owner_name)
    if (current_names | event_names) - covered:
        raise ValueError(f"Missing researched owners: {sorted((current_names | event_names) - covered)}")
    if event_owners.duplicated(["event_id", "eia_owner_name"]).any():
        raise ValueError("Duplicate event-owner share before ticker join")
    if event_owners.event_id.nunique() != 260:
        raise ValueError("National scram event count changed")
    directory = build_status_unit_directory(research)

    rows = []
    for owner in event_owners.to_dict("records"):
        available = research.loc[research.owner_name.eq(owner["eia_owner_name"])]
        # The EDF co-owner is already a separate EIA owner row. This special
        # research row describes an asset-level split, not Constellation's own
        # parent, and would otherwise double count the same interest.
        if owner["eia_owner_name"] == "Constellation Nuclear":
            available = available.loc[available.research_status.ne("historical_coowner")]
        matched = [row for _, row in available.iterrows() if applies(row, owner["event_date"])]
        if not matched:
            matched = [None]
        for candidate in matched:
            row = dict(owner)
            if candidate is None:
                row.update(parent_name="", ticker="", exchange="", ticker_status="unresolved_event_date",
                           research_status="", research_group="", ticker_source_url="",
                           historical_source_url="", ticker_notes="No sourced ticker interval covers event date")
            else:
                row.update(
                    parent_name=candidate.parent_name,
                    ticker=candidate.ticker,
                    exchange=candidate.exchange,
                    ticker_status=ticker_status(candidate),
                    research_status=candidate.research_status,
                    research_group=candidate.research_group,
                    ticker_source_url=candidate.source_url,
                    historical_source_url=candidate.historical_source_url,
                    ticker_notes=candidate.notes,
                )
            rows.append(row)
    links = pd.DataFrame(rows).sort_values(["event_date", "event_id", "eia_owner_name", "ticker"])
    links.to_csv(CURATED / "scram_event_ticker_links.csv", index=False)

    coverage = []
    for event_id, group in links.groupby("event_id", sort=True):
        owners = group.drop_duplicates("eia_owner_name")
        supported = group.loc[group.ticker_status.eq("dated_parent_security_supported"), "ticker"]
        provisional = group.loc[group.ticker_status.isin([
            "endpoint_supported_requires_event_review", "indirect_or_entity_lineage_unresolved",
        ]), "ticker"]
        coverage.append({
            "event_id": event_id,
            "event_date": group.event_date.iloc[0],
            "docket": group.docket.iloc[0],
            "reactor": group.reactor.iloc[0],
            "scope": group.scope.iloc[0],
            "existing_pjm_eligible": group.eligible.iloc[0],
            "owner_share_total_pct": float(owners.ownership_pct.sum()),
            "supported_tickers": ";".join(sorted(set(supported) - {""})),
            "provisional_tickers": ";".join(sorted(set(provisional) - {""})),
            "no_listed_owner_count": int(owners.eia_owner_name.isin(group.loc[group.ticker_status.isin([
                "no_direct_listed_common_equity", "no_listed_parent_on_event_date",
            ]), "eia_owner_name"]).sum()),
            "unresolved_owner_count": int(owners.eia_owner_name.isin(group.loc[group.ticker_status.isin([
                "unresolved_event_date", "indirect_or_entity_lineage_unresolved",
                "historical_owner_row_superseded", "unresolved",
            ]), "eia_owner_name"]).sum()),
        })
    coverage = pd.DataFrame(coverage).sort_values(["event_date", "event_id"])
    if not coverage.owner_share_total_pct.between(99.95, 100.05).all():
        raise ValueError("Event owner shares fail to sum to 100")
    coverage.to_csv(CURATED / "scram_event_ticker_coverage.csv", index=False)

    existing = pd.read_csv(PJM_MAPPING, dtype={"reactor_id": str}, keep_default_na=False)
    compared = coverage.merge(
        existing[["event_id", "public_tickers", "status"]],
        on="event_id", how="inner", validate="one_to_one",
    )
    compared["supported_matches_existing"] = compared.apply(
        lambda row: set(filter(None, row.supported_tickers.split(";")))
        == set(filter(None, row.public_tickers.split(";"))), axis=1,
    )
    compared["all_candidates_match_existing"] = compared.apply(
        lambda row: set(filter(None, (row.supported_tickers + ";" + row.provisional_tickers).split(";")))
        == set(filter(None, row.public_tickers.split(";"))), axis=1,
    )
    compared.to_csv(CURATED / "ticker_comparison_existing_pjm.csv", index=False)
    summary = {
        "research_owner_names": int(research.owner_name.nunique()),
        "nrc_status_names_in_ticker_directory": int(directory.nrc_status_unit_name.nunique()),
        "nrc_status_names_with_snapshot_ticker_candidate": int(
            directory.groupby("nrc_status_unit_name").ticker_at_owner_snapshot_candidate
            .apply(lambda values: values.ne("").any()).sum()
        ),
        "current_eia_owner_names_covered": len(current_names),
        "annual_event_owner_names_covered": len(event_names),
        "national_scram_candidates": len(coverage),
        "events_with_supported_ticker": int(coverage.supported_tickers.ne("").sum()),
        "events_with_provisional_ticker": int(coverage.provisional_tickers.ne("").sum()),
        "events_without_suggested_ticker": int(
            (coverage.supported_tickers.eq("") & coverage.provisional_tickers.eq("")).sum()
        ),
        "events_with_unresolved_owner": int(coverage.unresolved_owner_count.gt(0).sum()),
        "existing_pjm_events_compared": len(compared),
        "existing_pjm_supported_ticker_matches": int(compared.supported_matches_existing.sum()),
        "existing_pjm_all_candidate_ticker_matches": int(compared.all_candidates_match_existing.sum()),
    }
    (CURATED / "national_ticker_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
