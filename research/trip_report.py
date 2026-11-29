"""Generate the signal report from individual event estimates. Uses standard Python."""

import argparse
import json
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
STORM = "2022:37"


def render(results):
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
    positives = sum(r["adjusted_spread"] > 0 for r in val)
    return f"""# Can reactor trips signal a wider PJM power-price spread?

A candidate signal predicts that an unexpected reactor trip will widen the PJM RTO real-time minus day-ahead price spread over the next six full hours. The adjusted spread widened after **{positives} of {len(val)}** validation trips in 2023. The development average depends heavily on a single storm. These results give little support for using trip onset alone as a directional signal.

| Sample | Trips | Mean spread change | Median spread change | Mean real-time price change | Mean spread change, weather/load matched |
| --- | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(table)}

All changes are comparison-adjusted, in USD/MWh. On December 24, 2022 the adjusted spread widened by **${storm:.2f}/MWh**. PJM documented a maximum generation emergency that morning. This simultaneous grid stress complicates attribution to the trip. [PJM storm analysis, pp. 32 and 79](https://www.pjm.com/-/media/DotCom/library/reports-notices/special-reports/2023/20230717-winter-storm-elliott-event-analysis-and-recommendation-report.pdf)

**How the test works.** NRC event notices establish trip onset. For each qualifying trip, subtract the mean in the six complete hours before onset from the mean in the six complete hours after onset, skipping any partial hour. Subtract the average change at the same local hours and weekday up to four weeks either side. The last column uses the two comparison weeks closest in pre-trip temperature, dew point and load. [Methods and event estimates](reports/pjm_trip_response.md)

**What would qualify as a signal?** At the forecast cutoff, compare a baseline using calendar and available market data with the same model plus outage information. Measure the change in spread forecast error on unseen dates. The current study uses physical onset learned retrospectively and comparison weeks on both sides of each trip. It measures historical price response. Public notice availability, executable entry prices, costs and trading returns have yet to be tested. The 2024–2025 forecast test still needs verified day-ahead price posting times and versions. [Posting audit](reports/pjm_2023_posting_audit.md)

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
