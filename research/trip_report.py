"""Generate the signal report from individual event estimates. Uses standard Python."""

import argparse
import json
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
STORM = "2022:37"


def render(results):
    window_time = results.get("development", {}).get("event_window_time", "event")
    dev = results["development"]["archive"]["events"]
    val = results["validation"]["archive"]["events"]
    settled = results["validation"]["settled"]["events"]
    trimmed = [r for r in dev if r["event"] != STORM]
    samples = [("2018–2022", dev), ("2018–2022 excluding Dec 24, 2022", trimmed),
               ("2023", val), ("2023, settled prices", settled)]
    table = []
    for label, rows in samples:
        spreads = [r["adjusted_spread"] for r in rows]
        table.append(f"| {label} | {len(rows)} | {mean(spreads):+.2f} | {median(spreads):+.2f} "
                     f"| {mean(r['adjusted_rt'] for r in rows):+.2f} "
                     f"| {mean(r['weather_load_spread'] for r in rows):+.2f} |")
    storm = next(r["adjusted_spread"] for r in dev if r["event"] == STORM)
    dev_hits = sum(r["adjusted_spread"] > 0 for r in dev)
    validation_spreads = [r["adjusted_spread"] for r in val]
    positives = sum(spread > 0 for spread in validation_spreads)
    # Remove the trip most favorable to a narrowing signal.
    without_largest_decline = sorted(validation_spreads)[1:]
    return f"""# Can reactor trips signal a wider PJM power-price spread?

**A reactor trip alone is a poor signal for a wider PJM spread.** An unexpected loss of generation could push real-time prices above what the day-ahead market anticipated. In the six full hours after a trip, however, the real-time minus day-ahead spread widened relative to comparison weeks for just {dev_hits} of {len(dev)} development trips and **{positives} of {len(val)}** validation trips.

The 2018–2022 mean fell from ${mean(r['adjusted_spread'] for r in dev):.2f}/MWh to ${mean(r['adjusted_spread'] for r in trimmed):.2f}/MWh when the Winter Storm Elliott trip was excluded. That episode raises a narrower question about trips during grid emergencies, but the storm and trip effects are hard to disentangle.

The 2023 mean stayed negative with settled prices, with weather and load matching, and after excluding the largest decline ({mean(without_largest_decline):+.2f} USD/MWh). Six trips are too few to justify reversing the rule. A narrowing signal would need an independent test.

| Sample | Trips | Mean spread change | Median spread change | Mean real-time price change | Mean spread change, weather/load matched |
| --- | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(table)}

All changes are comparison-adjusted, in USD/MWh. On December 24, 2022 the adjusted spread widened by **${storm:.2f}/MWh**. PJM documented a maximum generation emergency that morning. This simultaneous grid stress complicates attribution to the trip. [PJM storm analysis, pp. 32 and 79](https://www.pjm.com/-/media/DotCom/library/reports-notices/special-reports/2023/20230717-winter-storm-elliott-event-analysis-and-recommendation-report.pdf)

**How the test works.** Event windows are anchored to the NRC **{('physical event' if window_time == 'event' else 'notification')} time** selected in `configs/pjm_pilot.toml`. For each qualifying trip, subtract the mean in the six complete hours before that timestamp from the mean in the six complete hours after it, skipping any partial hour. Subtract the average change at the same local hours and weekday up to four weeks either side. The last column uses the two comparison weeks closest in pre-window temperature, dew point and load. Notification-time mode requires a reviewed notification timestamp for every included event; it does not substitute event time when notification time is missing. [Methods and event estimates](reports/pjm_trip_response.md)

**What would qualify as a signal?** At the forecast cutoff, compare a baseline using calendar and available market data with the same model plus outage information. Measure the change in spread forecast error on unseen dates. This study uses the selected {('physical onset' if window_time == 'event' else 'NRC notification time')} retrospectively and comparison weeks on both sides of each trip. It measures historical price response. Public notice availability beyond the recorded notification time, executable entry prices, costs and trading returns have yet to be tested. The 2024–2025 forecast test still needs verified day-ahead price posting times and versions. [Posting audit](reports/pjm_2023_posting_audit.md)

**Reproduce.** From the repository root, run `python3 research/trip_report.py` to regenerate this file or add `--check` to verify it. The script recalculates the table from the committed individual trip estimates. [Event data](reports/pjm_trip_response.json) · [Hourly source rebuild](README.md#reproduce-the-signal-study)
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "reports/pjm_trip_response.json")
    parser.add_argument("--output", type=Path, default=ROOT / "report.md")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = render(json.loads(args.results.read_text()))
    if args.check:
        if not args.output.is_file() or args.output.read_text() != report:
            raise SystemExit(f"Report differs: {args.output}")
        print("Report matches the event-level calculation.")
    else:
        args.output.write_text(report)
