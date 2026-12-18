"""Case-level NRC narrative text screen for 125 near-full national scrams.

Run after review_scram_notices. Decisions are deliberately narrow: the notice
must affirm a trip and mention a specific possible cause. This is a candidate
screen, not a human confirmation of unplanned status or physical onset.
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path

from .review_scram_notices import ROOT, blocks


SOURCE = ROOT / "data/curated/national-reactors/national_scram_notice_review.csv"
OUT = SOURCE.with_name("national_near_full_case_review.csv")
SUMMARY = OUT.with_name("national_near_full_case_review_summary.json")

# These notices describe a trip during planned testing, without enough text to
# establish whether the trip itself was anticipated. The full notice is linked
# in every output row for later human/source follow-up.
TESTING_UNRESOLVED = {"2018:7", "2018:9", "2019:2", "2021:13", "2023:17"}
PLANNED_COASTDOWN = {"2020:34"}
TRIP = re.compile(
    r"\b(?:automatically\s+(?:tripped|scrammed)|automatic\s+(?:turbine\s+and\s+)?(?:reactor\s+)?(?:trip|scram)|"
    r"manually\s+(?:tripped|scrammed)|manual\s+(?:reactor\s+)?(?:trip|scram)|"
    r"reactor\s+(?:was\s+)?tripped|reactor\s+trip\s+(?:occurred|was initiated|caused)|"
    r"reactor\s+scram\s+occurred|turbine\s+trip\s+causing\s+reactor\s+trip|"
    r"turbine\s+trip/reactor\s+trip)\b", re.I)
RETRACTION = re.compile(r"THIS EVENT HAS BEEN RETRACTED|EVENT NOTIFICATION.*RETRACT|RETRACT.*EVENT NOTIFICATION", re.I)
CAUSE = re.compile(r"\b(?:due to|caused by|result(?:ing|ed) from|in response to|following (?:a|an|the)|"
                   r"initiated by|tripped on|scrammed on|when (?:the|a|an))\s+([^.!;\"]{5,120})", re.I)
FAULT = re.compile(r"\b(?:fault|fail(?:ure|ed|ing)?|loss|low|high|leak|degrad(?:ing|ed)|"
                   r"unexpect(?:ed|edly)|inadvertent|uncommanded|oscillat(?:ion|ions)|"
                   r"transient|drop(?:ped)?|trip(?:ped)?|clos(?:ed|ure)|pressur(?:e|izer)|"
                   r"water\s+level|flow|voltage|vibration|fire|smoke|hydrogen|vacuum|"
                   r"imbalance|runback|isolation|actuation)\b", re.I)
PLANNED_ACTIVITY = re.compile(r"\b(?:during\s+(?:[A-Za-z-]+\s+){0,6}testing|during\s+(?:[A-Za-z-]+\s+){0,6}maintenance|"
                              r"planned\s+maintenance\s+evolution|scheduled\s+monthly\s+swap|"
                              r"coast\s*down\s+for\s+.*?refueling|power\s+ascension\s+following\s+.*?refueling)\b", re.I)
# Source-checked phrases for reports whose initial heading describes the
# emergency notification rather than the trip cause, or whose cause is stated
# without a simple "due to" clause. Each must occur verbatim in the notice.
SOURCE_CAUSE_PHRASES = {
    "2018:43": "load rejection from the 500 kV offsite electrical system",
    "2020:20": "due to group 1 of control rod bank 'B' fully inserting into the core",
    "2023:13": "due to fault on 2GT transformer",
    "2023:28": "all 4 turbine control valves closed resulting in a reactor protection system",
    "2023:32": "unexpected closure of the condenser air ejector regulator",
}


def concise_evidence(narrative, match):
    """Keep the notice heading and nearby trip statement without website footer."""
    clean = " ".join(narrative.split())
    if not match:
        return clean[:420]
    start = max(0, match.start() - 100)
    end = min(len(clean), match.end() + 260)
    return clean[start:end]


def main():
    with SOURCE.open(newline="", encoding="utf-8") as handle:
        source_rows = list(csv.DictReader(handle))
    candidates = [row for row in source_rows if row["review_status"] == "near_full_scram_requires_review"]
    if len(candidates) != 125:
        raise ValueError(f"Expected 125 candidate rows, found {len(candidates)}")
    decisions = []
    for row in candidates:
        body = blocks((ROOT / row["snapshot_path"]).read_bytes())[row["notification_number"]]
        narrative = body.split("Event Text", 1)[-1]
        lead = " ".join(narrative.split())[:2400]
        match = TRIP.search(lead)
        causal_lead = re.split(r"\b(?:this event is being reported|this notification is being made)\b",
                               lead[:1100], maxsplit=1, flags=re.I)[0]
        cause = next((m for m in CAUSE.finditer(causal_lead)
                      if FAULT.search(m[1]) and not re.search(
                          r"\b(?:reactor protection system actuation|(?:automatic|manual) reactor trip|"
                          r"following the trip|reactor trip actuation|the scram)\b", m[1], re.I)
                      and not re.search(r"^following the isolation|^when a turbine trip\s*/\s*reactor trip occurred",
                                        m[0], re.I)), None)
        override = SOURCE_CAUSE_PHRASES.get(row["event_id"], "")
        if override and override.casefold() not in lead.casefold():
            raise ValueError(f"Missing source-checked cause phrase for {row['event_id']}")
        if override:
            cause = re.search(re.escape(override), lead, re.I)
        activity = PLANNED_ACTIVITY.search(lead[:650])
        retracted = bool(RETRACTION.search(body))
        event_id = row["event_id"]
        if retracted:
            decision = "retracted_exclude"
            reason = "NRC report explicitly marks this event notification retracted."
            evidence = "THIS EVENT HAS BEEN RETRACTED"
        elif event_id in PLANNED_COASTDOWN:
            decision = "planned_coastdown_exclude_clean_sample"
            reason = "Automatic trip occurred during a preexisting refueling coastdown; incremental unplanned supply loss is not isolated."
            evidence = concise_evidence(lead, re.search(r"coast\s*down", lead, re.I))
        elif event_id in TESTING_UNRESOLVED:
            decision = "unknown_trip_intent_during_testing"
            reason = "Notice confirms trip during planned testing but does not establish whether the trip itself was anticipated."
            evidence = concise_evidence(lead, re.search(r"test(?:ing)?", lead, re.I))
        elif activity and not re.search(r"\b(?:unplanned|unexpected|inadvertent|failed|failure|fault)\b", lead[:650], re.I):
            decision = "unknown_trip_intent_during_planned_activity"
            reason = "Notice places the trip during a planned activity without clear affirmative evidence that this trip was unexpected."
            evidence = concise_evidence(lead, activity)
        elif not match:
            decision = "unknown_trip_evidence"
            reason = "No affirmative trip statement matched the source narrative rule; manual review required."
            evidence = lead[:420]
        elif not cause:
            decision = "automatic_trip_plannedness_unverified"
            reason = "Notice confirms a trip from near-full power but does not identify a specific unplanned fault or operating trigger in its lead narrative."
            evidence = concise_evidence(lead, match)
        else:
            decision = "fault_trip_text_supported_candidate"
            reason = "Text screen finds a trip from at least 90% initial power and a possible fault or operating trigger. Plannedness and physical onset require human source review."
            evidence = concise_evidence(lead, cause)
        decisions.append({
            "event_id": event_id, "reactor": row["reactor"], "scope": row["scope"],
            "initial_power_pct_notice": row["initial_power_pct_notice"],
            "decision": decision, "decision_reason": reason, "nrc_evidence_excerpt": evidence,
            "nrc_event_number": row["notification_number"], "matched_report_url": row["matched_report_url"],
            "snapshot_sha256": row["snapshot_sha256"], "notice_event_header_utc": row["notice_event_header_utc"],
            "nrc_received_utc": row["nrc_received_utc"], "public_posted_utc": "",
            "physical_onset_reviewed": False, "planned_activity_context": bool(activity),
            "identified_cause_phrase": cause[0] if cause else "",
        })
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(decisions[0]))
        writer.writeheader()
        writer.writerows(decisions)
    counts = dict(sorted(Counter(row["decision"] for row in decisions).items()))
    summary = {"reviewed_candidates": len(decisions), "decision_counts": counts,
               "method": "Heuristic NRC narrative text screen, not human confirmation. Trip and possible causal phrase required. Testing/planned-activity cases with unclear trip intent remain unknown. Header event clock is not physical-onset verified; public posting clock is unknown."}
    SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
