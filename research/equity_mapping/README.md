# Reactor-to-equity mapping

This work starts from the 40 reviewed, unplanned PJM trip events in 2018–2023. They involve 20 distinct NRC reactor dockets. `python -m research.equity_mapping.build_universe` rebuilds `data/curated/equity-mapping/events_to_map.csv`, `reactor_universe.csv`, and the input hash record. Preserve the eight-digit NRC docket (including its leading zero) as `reactor_id`.

## Relationship to establish for each event date

1. Match the NRC reactor docket to the physical plant and EIA generator. Keep unit and site distinct.
2. Record each licensed operator and each direct/co-owner separately, with ownership percentage where supported.
3. Trace each owner to its economic parent on the event date. Record whether generation economics were merchant, regulated, or transferred by a contract. Operation alone is not proof of economic exposure.
4. Resolve each public parent to a security that actually traded on the event date. Keep stable issuer/security identifiers and a dated ticker history. A private or government owner receives no public ticker.

The row format is `data/manifests/asset_security_exposure_template.csv`. The reviewed rows must identify their source document, URL, and page/section, plus legal effective time, public announcement time, and end of validity. An annual EIA ownership snapshot is evidence for that year, but a transaction filing is needed to place a change within the year. Use `needs_review` when an interval, percentage, or public parent cannot be established from primary evidence. Do not fill uncertain dates or securities by name similarity.

Primary starting points: [EIA-860 annual detailed data](https://www.eia.gov/electricity/data/eia860/index.php) for generator-level ownership; [NRC reactor records](https://www.nrc.gov/info-finder) and license transfers for licensee/operator changes; SEC filings and issuer releases for parent-company transactions and listed securities.

## Acceptance checks

- Every eligible event joins to exactly one reactor docket and a dated ownership assessment.
- Direct/co-owner percentages do not exceed 100% at any event date; an operator is never counted as owner by default.
- A dated security row is active only after its public announcement and legal effective time. Delistings, spin-offs, bankruptcies, and private periods remain explicit.
- Every positive ticker assignment has source-backed corporate lineage. Unresolved or private exposure is recorded explicitly, not silently dropped.
- `validate_exposures` returns no exceptions for rows marked `reviewed`; event-date coverage and unresolved rows are reported separately.

Only after those checks should an equity event study align first public outage information with the issuer's trading session and calculate abnormal return versus a market/utility benchmark.
