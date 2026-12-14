"""Build reports/derating_signal.html from reports/derating_signal.json."""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
d = json.loads((ROOT / "reports/derating_signal.json").read_text())["thresholds"]
b64 = lambda n: "data:image/png;base64," + base64.b64encode((ROOT / "reports/figures" / n).read_bytes()).decode()
t5, t8, t10 = d["500"], d["800"], d["1000"]


def row(label, q):
    s = q["spread"]
    return (f'<tr><td>{label}</td><td class="n">{s["n"]}</td><td class="n">{s["mean"]:+.2f}</td><td class="n">{s["median"]:+.2f}</td>'
            f'<td class="n">{s["positive"]}</td><td>[{s["boot_mean_ci95"][0]:+.1f}, {s["boot_mean_ci95"][1]:+.1f}]</td><td class="n">{s["perm_p"]:.2f}</td></tr>')


table = ""
for thr, t in (("500 MW", t5), ("800 MW", t8), ("1,000 MW", t10)):
    table += f'<tr><td colspan="7" style="background:#f1f3f7"><b>Drop of {thr} or more</b> · {t["detected"]} detected, {t["midnight_detected"]} at midnight</td></tr>'
    table += row("All events, midnight steps removed", t["ex_midnight"])
    table += row("Known NRC trips only", t["nrc_trips"])
    table += row("Unexplained derates (not NRC, not midnight)", t["derates_non_midnight"])
    table += row("Unexplained derates that recover within 72 h", t["derates_non_midnight_recover_72h"])

html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Deriving a derating signal</title>
<style>
:root{{--ink:#1d2330;--muted:#5b6475;--line:#dde1e8;--bg:#fafbfc;--navy:#0a1628;--red:#cc0000}}
*{{box-sizing:border-box}}body{{margin:0;font:17px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}}
main{{max-width:860px;margin:0 auto;padding:28px 24px 60px}}h1{{font-size:32px;line-height:1.2;margin:8px 0}}h2{{font-size:24px;margin:46px 0 8px;padding-top:12px;border-top:1px solid var(--line)}}
p{{margin:10px 0}}code{{font:14px ui-monospace,Menlo,monospace;background:#eef0f4;padding:1px 5px;border-radius:4px}}pre{{background:#1d2330;color:#e8ebf0;padding:14px 16px;border-radius:8px;overflow:auto;font:13.5px/1.5 ui-monospace,Menlo,monospace}}pre code{{background:none;color:inherit}}
.call{{background:var(--navy);color:#fff;border-radius:14px;padding:14px 20px;margin:18px 0;font-weight:700}}
.box{{border-radius:10px;padding:12px 18px;margin:16px 0;border:1px solid}}.box b.t{{display:block;font-size:12px;letter-spacing:.07em;text-transform:uppercase;margin-bottom:2px}}
.plain{{background:#e8f1fa;border-color:#c6dcf1}}.plain b.t{{color:#2a6fb0}}.warn{{background:#fdf4e3;border-color:#f0d9a8}}.warn b.t{{color:#b7791f}}
table{{border-collapse:collapse;width:100%;margin:14px 0;font-size:14.5px;background:#fff}}th,td{{border:1px solid var(--line);padding:6px 9px;text-align:left;vertical-align:top}}th{{background:#f1f3f7}}td.n,th.n{{text-align:right;font-variant-numeric:tabular-nums}}
img{{max-width:100%;border:1px solid var(--line);border-radius:8px;background:#fff}}figcaption{{font-size:14px;color:var(--muted);margin-top:4px}}
</style></head><body><main>
<h1>A derating signal from hourly nuclear output</h1>
<p style="color:var(--muted);font-size:19px">Trips are rare, so I built a detector for any sudden drop in a region's nuclear output and tested whether prices react.</p>
<div class="call">Result: about {t5["ex_midnight"]["spread"]["n"] / 36:.0f}× more events than trips alone, and still no consistent price move after a derating.</div>

<h2>1. The idea</h2>
<p>A <b>derating</b> is a reactor producing less than normal, whether from a full trip or a partial power cut. They happen far more often than full trips, so they give more events and tighter estimates. The data comes from EIA's grid monitor, which reports <b>hourly nuclear generation</b> for each grid operator. No NRC notice is needed, and the timestamp is the hour itself.</p>
<div class="box plain"><b class="t">Plain words</b>If a 1,000 MW reactor goes offline, regional nuclear output drops by about 1,000 MW within an hour or two. The detector looks for exactly that shape: a quick, lasting step down.</div>

<h2>2. How the detector works</h2>
<ol>
<li><b>Clean the series.</b> Remove one-to-few-hour spikes far from the surrounding level, which are reporting glitches (PJM shows a 46 GW reading in a 31 GW fleet).</li>
<li><b>Look for a step.</b> Compare the median of the five hours before an hour with the median of the four hours after it. A drop of at least X MW is a candidate. I tried X = 500, 800 and 1,000 MW.</li>
<li><b>Keep only sudden steps.</b> At least 70% of the drop must occur across a two-hour span. That removes slow planned ramp-downs.</li>
<li><b>Keep only lasting steps.</b> The four hours after must stay down, which removes brief dips.</li>
<li><b>Merge repeats.</b> Detections within six hours are one event.</li>
</ol>

<h2>3. Does it find real events?</h2>
<p>I checked it against the {t5["nrc_trips_in_span"]} NRC-documented PJM trips in the same period (mid-2018 to 2023). At 500 MW it found <b>{t5["nrc_trips_found"]} of {t5["nrc_trips_in_span"]}</b>. At 800 MW it found {t8["nrc_trips_found"]}, and at 1,000 MW only {t10["nrc_trips_found"]}, because many trips are smaller than a full reactor or start below full power. The median size of the drop it saw at known trips was about {t5["median_step_trips_found"]:,.0f} MW, consistent with one unit.</p>
<p>It also finds much more: <b>{t5["detected"]} events at 500 MW</b>, about {t5["per_year"]} a year, against roughly 7 trips a year.</p>

<h2>4. A data pattern I had to filter</h2>
<figure><img src="{b64('slide_6_derating_hours.png')}" alt="Steps by hour of day"><figcaption>Hour-of-day pattern of 500 MW steps in PJM nuclear output.</figcaption></figure>
<p>Real surprises should be spread evenly across the day. They aren't. Steps pile up at <b>midnight</b> and <b>10 pm</b> local time, in both directions.</p>
<ul>
<li><b>Midnight:</b> {t5["midnight_detected"]} of the {t5["detected"]} detected events begin at midnight, and only {t5["midnight_nrc_matched"]} are NRC trips. Rises are as common as drops, and only 54% of these events return to normal within 72 hours (91% for other events). That looks like scheduled changes or a reporting boundary, not surprises. I set aside midnight events unless they match an NRC trip.</li>
<li><b>10 pm:</b> about 90% of these drops reverse within 8 hours, so the "lasting step" rule already ignores them. Only 8 detected events start at 10 pm, an ordinary number.</li>
</ul>
<div class="box warn"><b class="t">Caution</b>I don't know why these clusters exist. I chose the filter after seeing the pattern, which is a judgment call. Results are shown with and without it.</div>

<h2>5. Do prices react?</h2>
<p>I ran the same PJM estimator as for trips (spread after minus before, against nearby weeks) on every detected event from mid-2018 to 2023. The Winter Storm Elliott week (Dec 21–26, 2022) is excluded.</p>
<figure><img src="{b64('slide_7_derating_results.png')}" alt="Spread change by event type"><figcaption>Each dot is a mean; each bar a 95% interval.</figcaption></figure>
<table><tr><th>Group</th><th class="n">Events</th><th class="n">Mean</th><th class="n">Median</th><th class="n">Widened</th><th>95% CI (mean)</th><th class="n">Perm. p</th></tr>{table}</table>
<div class="box plain"><b class="t">Reading it</b>
<ul><li><b>Main result:</b> {t5["ex_midnight"]["spread"]["n"]} events at 500 MW or more give a mean of {t5["ex_midnight"]["spread"]["mean"]:+.2f} $/MWh (p = {t5["ex_midnight"]["spread"]["perm_p"]:.2f}). The confidence interval is {t5["ex_midnight"]["spread"]["boot_mean_ci95"][0]:+.1f} to {t5["ex_midnight"]["spread"]["boot_mean_ci95"][1]:+.1f}, about {8.5 * 2 / (t5["ex_midnight"]["spread"]["boot_mean_ci95"][1] - t5["ex_midnight"]["spread"]["boot_mean_ci95"][0]):.1f}× tighter than for trips alone.</li>
<li><b>Bigger drop, bigger move?</b> No. The rank correlation between the size of the drop and the spread change is {t5["drop_vs_spread_spearman"]["rho"]:+.2f} (p = {t5["drop_vs_spread_spearman"]["p"]:.2f}).</li>
<li><b>One borderline cell:</b> unexplained derates of 1,000 MW or more (n = {t10["derates_non_midnight"]["spread"]["n"]}) average {t10["derates_non_midnight"]["spread"]["mean"]:+.2f} (p = {t10["derates_non_midnight"]["spread"]["perm_p"]:.2f}). It is one of about 30 subgroup comparisons, so a result this size is expected by chance. Treat it as a lead to retest with more data, not a finding.</li></ul></div>

<h2>6. Limits</h2>
<ul>
<li><b>Planned vs. unplanned is unresolved.</b> The detector sees a drop, not why. Planned outages can look sudden, and they are known in advance, so they shouldn't move prices. The unexplained derates are therefore a mix. The NRC-matched events are the only ones I know are unplanned.</li>
<li><b>Regional totals.</b> The data is the whole PJM fleet, not individual reactors, so a small derate can hide behind other units' normal changes.</li>
<li><b>Timing precision.</b> The onset is an hour, not a minute, and I haven't verified how soon EIA publishes each hour, so this isn't yet a tradeable-in-real-time signal.</li>
<li><b>Self-reported data.</b> Some PJM hours are missing (2.3%) or glitchy, including one 70-day gap.</li>
<li><b>Confounding.</b> The weather-and-load-matched check (events after filtering) gives {d["500"]["ex_midnight_weather_load"]["mean"]:+.2f} (p = {d["500"]["ex_midnight_weather_load"]["perm_p"]:.2f}), but unusual weather that causes derates, such as heat limiting cooling water, is not controlled for in detail.</li>
<li><b>Same reviewer caveat.</b> The NRC trips used for validation were labeled by an AI reviewer.</li>
<li><b>PJM only so far.</b> MISO nuclear data is downloaded, but I haven't run the price test there.</li>
</ul>

<h2>7. What this means</h2>
<p>Using derating events in place of trips cuts the uncertainty by more than half and still shows no consistent price move. Together with the earlier trip and MISO results, a sudden loss of nuclear output isn't a reliable standalone price signal. The one lead worth retesting is the largest unexplained derates (1,000 MW or more).</p>

<h2>8. Reproduce</h2>
<pre><code>python research/derating_collect.py   # EIA hourly nuclear output, PJM and MISO (no key needed)
python research/derating_signal.py    # detector, NRC validation, price response
python research/make_figures.py       # charts
python research/make_derating_html.py # this page</code></pre>
<p>Outputs: <code>data/curated/derating/</code> and <code>reports/derating_signal.json</code>.</p>
</main></body></html>"""
(ROOT / "reports/derating_signal.html").write_text(html)
print("wrote reports/derating_signal.html")
