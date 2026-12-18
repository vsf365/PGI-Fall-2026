"""Compare event-year EIA-860 owner shares with adjacent annual surveys.

Annual agreement is useful triage, not proof of legal ownership at an event
hour. Dated transaction evidence takes precedence over survey continuity.
"""

import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
CURATED = ROOT / "data/curated/national-reactors"


def main() -> None:
    annual = pd.read_csv(CURATED / "eia860_historical_nuclear_owners.csv", keep_default_na=False,
                         dtype={"eia_plant_code": str, "eia_generator_id": str})
    links = pd.read_csv(CURATED / "scram_event_ticker_links.csv", keep_default_na=False,
                        dtype={"docket": str, "eia_plant_code": str, "eia_generator_id": str})
    keys = ["event_id", "eia_plant_code", "eia_generator_id", "eia_owner_name"]
    owner_rows = links.drop_duplicates(keys).copy()
    if len(owner_rows) != 463:
        raise ValueError(f"Expected 463 unique event-owner rows, got {len(owner_rows)}")
    annual["survey_year"] = annual.survey_year.astype(int)
    annual["ownership_pct"] = annual.ownership_pct.astype(float)
    unit_key = ["survey_year", "eia_plant_code", "eia_generator_id"]
    unit_years = set(map(tuple, annual[unit_key].itertuples(index=False, name=None)))
    shares = annual.groupby(unit_key + ["eia_owner_name"]).ownership_pct.sum().to_dict()
    output = []
    for row in owner_rows.itertuples(index=False):
        year = int(row.event_year)
        key = (str(row.eia_plant_code), str(row.eia_generator_id))
        observations = {}
        for direction, adjacent_year in (("prior", year - 1), ("next", year + 1)):
            unit_seen = (adjacent_year, *key) in unit_years
            observed = shares.get((adjacent_year, *key, row.eia_owner_name)) if unit_seen else None
            observations[f"{direction}_survey_year"] = adjacent_year if unit_seen else ""
            observations[f"{direction}_owner_share_pct"] = observed if observed is not None else ""
            observations[f"{direction}_unit_seen_owner_absent"] = bool(unit_seen and observed is None)
        comparison = [float(observations[f"{direction}_owner_share_pct"])
                      for direction in ("prior", "next")
                      if observations[f"{direction}_owner_share_pct"] != ""]
        missing_owner = any(observations[f"{direction}_unit_seen_owner_absent"] for direction in ("prior", "next"))
        if row.ownership_override_source_url:
            status = "dated_override"
        elif missing_owner or any(abs(value - float(row.ownership_pct)) > 0.05 for value in comparison):
            status = "adjacent_survey_disagrees"
        elif len(comparison) == 2:
            status = "both_adjacent_surveys_agree"
        elif len(comparison) == 1:
            status = "one_adjacent_survey_agrees"
        else:
            status = "no_adjacent_survey_owner_observation"
        output.append({
            "event_id": row.event_id, "event_date": row.event_date, "docket": row.docket,
            "eia_plant_code": row.eia_plant_code, "eia_generator_id": row.eia_generator_id,
            "eia_owner_name": row.eia_owner_name, "event_year": year,
            "event_year_owner_share_pct": row.ownership_pct,
            "ownership_override_source_url": row.ownership_override_source_url,
            "continuity_status": status, **observations,
            "limitation": "Adjacent annual EIA survey agreement does not establish ownership at the event date",
        })
    result = pd.DataFrame(output).sort_values(keys)
    result.to_csv(CURATED / "event_owner_annual_continuity.csv", index=False)
    provisional = links.loc[links.ticker_status.eq("endpoint_supported_requires_event_review")].merge(
        result[keys + ["continuity_status", "prior_survey_year", "prior_owner_share_pct",
                       "next_survey_year", "next_owner_share_pct"]],
        on=keys, validate="many_to_one")
    provisional = provisional[["event_id", "event_date", "docket", "eia_owner_name",
                               "ownership_pct", "ticker", "continuity_status",
                               "prior_survey_year", "prior_owner_share_pct",
                               "next_survey_year", "next_owner_share_pct",
                               "ticker_source_url", "historical_source_url"]]
    provisional.to_csv(CURATED / "provisional_ticker_continuity_queue.csv", index=False)
    summary = {"event_owner_rows": len(result), "events": int(result.event_id.nunique()),
               "status_counts": {k: int(v) for k, v in result.continuity_status.value_counts().sort_index().items()},
               "provisional_ticker_owner_rows": len(provisional),
               "provisional_continuity_counts": {
                   k: int(v) for k, v in provisional.continuity_status.value_counts().sort_index().items()},
               "method": "Adjacent annual EIA-860 comparison only; not a point-in-time legal owner audit."}
    (CURATED / "event_owner_annual_continuity_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
