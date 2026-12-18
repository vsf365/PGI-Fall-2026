"""Audit national owner/ticker candidates without upgrading provisional links."""

from pathlib import Path
import json

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/curated/national-reactors"
PJM = ROOT / "data/curated/equity-mapping/event_coverage.csv"


def main() -> None:
    owners = pd.read_csv(DATA / "scram_event_eia860_owner_candidates.csv", dtype={"docket": str}, keep_default_na=False)
    links = pd.read_csv(DATA / "scram_event_ticker_links.csv", dtype={"docket": str}, keep_default_na=False)
    coverage = pd.read_csv(DATA / "scram_event_ticker_coverage.csv", dtype={"docket": str}, keep_default_na=False)
    researched = pd.read_csv(DATA / "owner_ticker_research.csv", keep_default_na=False)
    reviewed = pd.read_csv(PJM, dtype={"reactor_id": str}, keep_default_na=False)

    assert owners.event_id.nunique() == coverage.event_id.nunique() == 260
    assert coverage.docket.str.len().eq(8).all()
    assert not owners.duplicated(["event_id", "eia_owner_name"]).any()
    assert not links.duplicated(["event_id", "eia_owner_name"]).any()
    assert set(owners.event_id) == set(links.event_id) == set(coverage.event_id)
    assert set(owners.eia_owner_name) <= set(researched.owner_name)
    owner_columns = list(owners.columns)
    pd.testing.assert_frame_equal(
        owners[owner_columns].sort_values(["event_id", "eia_owner_name"]).reset_index(drop=True),
        links[owner_columns].sort_values(["event_id", "eia_owner_name"]).reset_index(drop=True),
        check_dtype=False,
    )
    assert owners.source_url.ne("").all()
    assert owners.notice_url.ne("").all()
    assert links.ticker_status.ne("").all()
    assert not links.loc[links.ticker.ne(""), "ticker_source_url"].eq("").any()
    owner_totals = owners.groupby("event_id").ownership_pct.sum()
    assert owner_totals.between(99.95, 100.05).all()
    assert reviewed.event_id.nunique() == 40

    comparison = coverage.merge(reviewed[["event_id", "public_tickers"]], on="event_id", validate="one_to_one")
    comparison["candidate_tickers_match_reviewed"] = comparison.apply(
        lambda row: set(filter(None, (row.supported_tickers + ";" + row.provisional_tickers).split(";")))
        == set(filter(None, row.public_tickers.split(";"))), axis=1,
    )
    assert comparison.candidate_tickers_match_reviewed.all()
    supported = links.loc[links.ticker_status.eq("dated_parent_security_supported")]
    assert set(supported.event_id) == set(coverage.loc[coverage.supported_tickers.ne(""), "event_id"])
    provisional = links.loc[links.ticker_status.eq("endpoint_supported_requires_event_review")]
    priority = provisional.groupby(["eia_owner_name", "ticker"], as_index=False).agg(
        affected_events=("event_id", "nunique"),
        first_event_date=("event_date", "min"),
        last_event_date=("event_date", "max"),
        primary_source=("ticker_source_url", "first"),
        historical_source=("historical_source_url", "first"),
    ).sort_values(["affected_events", "eia_owner_name"], ascending=[False, True])
    priority.to_csv(DATA / "ticker_event_date_review_queue.csv", index=False)
    unresolved = links.loc[links.ticker_status.isin([
        "indirect_or_entity_lineage_unresolved", "unresolved_event_date",
    ]), ["event_id", "event_date", "docket", "reactor", "eia_owner_name", "ownership_pct", "ticker", "ticker_status", "ticker_source_url"]]
    unresolved.to_csv(DATA / "ticker_unresolved_queue.csv", index=False)
    summary = {
        "national_candidate_events": int(coverage.event_id.nunique()),
        "candidate_dockets": int(coverage.docket.nunique()),
        "owner_share_total_min_pct": float(owner_totals.min()),
        "owner_share_total_max_pct": float(owner_totals.max()),
        "event_owner_names_covered_by_research": int(owners.eia_owner_name.nunique()),
        "events_with_supported_ticker": int(coverage.supported_tickers.ne("").sum()),
        "events_with_provisional_ticker": int(coverage.provisional_tickers.ne("").sum()),
        "events_without_ticker_candidate": int((coverage.supported_tickers.eq("") & coverage.provisional_tickers.eq("")).sum()),
        "events_with_unresolved_owner": int(coverage.unresolved_owner_count.gt(0).sum()),
        "provisional_endpoint_owner_names": int(priority.eia_owner_name.nunique()),
        "provisional_endpoint_owner_rows": len(provisional),
        "annual_survey_owner_rows_requiring_event_date_review": int(links.ownership_timing_status.eq("annual_survey_requires_event_date_review").sum()),
        "ticker_rows_with_blank_exchange": int(links.ticker.ne("").mul(links.exchange.eq("")).sum()),
        "reviewed_pjm_events_matching_all_candidates": int(comparison.candidate_tickers_match_reviewed.sum()),
        "reviewed_pjm_events": len(comparison),
    }
    (DATA / "ticker_audit_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
