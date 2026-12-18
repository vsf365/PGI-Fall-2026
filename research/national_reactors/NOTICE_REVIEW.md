# National scram notice review

Run `python -m research.national_reactors.review_scram_notices` from the repository root. The script reads the 260-row national candidate universe and the two existing pilot review ledgers. It fetches NRC event notification reports into `data/raw/nrc/national-notices/`, matches **the event number inside the report body**, and writes `data/curated/national-reactors/national_scram_notice_review.csv` plus a JSON summary. Cached HTML is reused. The raw HTML directory is ignored by Git, so a fresh clone must fetch the reports again; the curated table records the report URL and SHA-256 of the retrieved HTML.

## Current results

All 260 event numbers were found in official NRC reports. In 219 cases, the date embedded in the old candidate URL differs from the date of the report containing the event number. For example, EN 53147 is in the January 4, 2018 report, whereas the candidate URL points to January 5. The corrected URL and local snapshot hash are recorded per row. This is a source correction, **not** evidence of the notice's historical public posting time.

| Status | Count | Interpretation |
| --- | ---: | --- |
| `confirmed_unplanned_near_full_pjm` | 40 | Existing human-reviewed PJM eligibility; not a new national confirmation |
| `near_full_scram_requires_review` | 125 | NRC unit table shows at least 90% initial power; plannedness and exact onset still require review |
| `below_90_initial_power_requires_review` | 63 | NRC unit table shows less than 90% initial power |
| `planned_cue_requires_review` | 3 | Narrative mentions planned shutdown or outage; all three also have initial power below 90% |
| `power_or_unit_ambiguous_requires_review` | 1 | Unit table power could not be assigned reliably |
| `unplanned_reviewed_other_exclusion` | 19 | Existing ledger reviewed as unplanned but excluded for other eligibility reasons |
| `ambiguous_reviewed` | 3 | Existing ledger says ambiguous |
| `planned_reviewed` | 1 | Existing ledger says planned |
| `not_a_trip_reviewed` | 0 | Existing ledger says not a trip; in this run that candidate also carries a retraction flag |
| `retracted` | 5 | NRC candidate retracted in existing ledger |

These statuses are mutually exclusive. Outside PJM, the new rows are **triage, not completed manual classifications**. Do not treat the 125 near-full candidates as confirmed unplanned trades. The `planned_language_cue` is a text search and can describe surrounding maintenance without making the scram planned.

## Clocks and limitations

The NRC `Event Date/Time` header is recorded as `notice_event_header_utc`; the existing manually reviewed physical onset, when present, is kept separately as `reviewed_physical_onset_utc`. All 260 reports have parseable header event and NRC receipt (`Notification Date/Time`) fields. Header time can be a midnight placeholder or differ from the narrative. Five of 58 reviewed physical onset times differ from the notice header, including known midnight placeholders. For the unreviewed national candidates, the physical onset has **not** been established from the narrative.

NRC `Notification Time` is receipt by the agency. It is not a verified first public posting timestamp. `public_posted_utc` is intentionally blank in every row. The local retrieval timestamp is in 2026 and cannot be used as a historical information cutoff.

The near-full threshold is a screening rule on the unit table's `Initial PWR`, not a causal estimate of MW lost or proof of an unplanned outage. A later national equity or electricity test must finish case-level plannedness, physical onset, matching unit, and publication timing review before making a tradable claim.

## Near-full narrative screen

Run `python -m research.national_reactors.review_near_full_cases` after the main notice review. This writes `national_near_full_case_review.csv` and a JSON summary alongside the first review table. Every one of the 125 near-full candidates has a decision, concise NRC passage, source URL, and snapshot hash. The screen requires an explicit trip statement and a possible causal fault or operating trigger. It excludes tautological reporting language such as a safety-system actuation *following* a trip. A handful of cause phrases are pinned explicitly in the script where an emergency-notification heading describes a different fact from the trip cause.

The final screen has **100 `fault_trip_text_supported_candidate`**, **14 `automatic_trip_plannedness_unverified`**, **5 `unknown_trip_intent_during_testing`**, **4 `unknown_trip_intent_during_planned_activity`**, **1 planned refueling coastdown exclusion**, and **1 explicit NRC retraction**. The retracted event is `2020:28`; the earlier ledger did not mark it retracted. The 100 are *source-text candidates*, not human-confirmed unplanned events. The text screen can miss nuance, especially a planned test's intent or a prior market announcement. All 125 still lack a verified historical public posting clock, and their header event time has not been reconciled to the physical onset narrative.
