"""Build reports/miso_analysis.html from reports/miso_study.json and data/curated/miso/trips.csv."""
import base64
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
m = json.loads((ROOT / "reports/miso_study.json").read_text())
trips = pd.read_csv(ROOT / "data/curated/miso/trips.csv", parse_dates=["onset_utc"])
img = "data:image/png;base64," + base64.b64encode((ROOT / "reports/figures/slide_4_miso.png").read_bytes()).decode()
f1 = lambda x: f"{x:+.1f}"
f2 = lambda x: f"{x:+.2f}"
ci = lambda s: f"[{s['boot_ci95'][0]:+.1f}, {s['boot_ci95'][1]:+.1f}]" if 'boot_ci95' in s else f"[{s['boot_mean_ci95'][0]:+.1f}, {s['boot_mean_ci95'][1]:+.1f}]"

reg, rt, nh = m["regional"]["spread"], m["regional"]["rt"], m["nearest_hub"]["spread"]
pj, po, por = m["pjm"]["spread"], m["pooled"]["spread"], m["pooled"]["rt"]
lag = m["notice_lag_hours"]
nl, nlr = m["notified_lag"]["spread"], m["notified_lag"]["rt"]
ev = {e["event"]: e for e in m["events"]}

rows = ""
for t in trips.sort_values("onset_utc").itertuples():
    e = ev.get(t.event_id)
    if t.eligible and e:
        res = f'<td class="n">{e["adjusted_spread"]:+.1f}</td><td class="n">{e["adjusted_rt"]:+.1f}</td>'
        status = "measured"
    elif t.eligible:
        res, status = '<td class="n">–</td><td class="n">–</td>', "dropped: within a day of another candidate"
    else:
        res, status = '<td class="n">–</td><td class="n">–</td>', f"excluded: started at {t.initial_power_pct:.0f}% power (<90%)"
    rows += (f"<tr><td>{t.facility} {t.unit}</td><td>{t.onset_utc:%Y-%m-%d %H:%M}</td><td>{'automatic' if t.scram_type.startswith('A') else 'manual'}</td>"
             f'<td class="n">{t.initial_power_pct:.0f}%</td><td class="n">{t.notice_lag_hours:.1f}</td><td>{status}</td>{res}</tr>')

lagrows = ""
for k, v in m["lags"].items():
    s, r = v["spread"], v["rt"]
    lagrows += (f'<tr><td class="n">{k} h</td><td class="n">{s["mean"]:+.2f}</td><td class="n">{s["median"]:+.2f}</td>'
                f'<td class="n">{r["mean"]:+.2f}</td><td class="n">{r["median"]:+.2f}</td><td class="n">{r["positive"]}/{r["n"]}</td><td class="n">{r["perm_p"]:.2f}</td></tr>')
lagrows += (f'<tr class="key"><td class="n">actual NRC delay</td><td class="n">{nl["mean"]:+.2f}</td><td class="n">{nl["median"]:+.2f}</td>'
            f'<td class="n">{nlr["mean"]:+.2f}</td><td class="n">{nlr["median"]:+.2f}</td><td class="n">{nlr["positive"]}/{nlr["n"]}</td><td class="n">{nlr["perm_p"]:.2f}</td></tr>')

html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>MISO out-of-sample analysis</title>
<style>
:root{{--ink:#1d2330;--muted:#5b6475;--line:#dde1e8;--bg:#fafbfc;--blue:#2a6fb0;--blue-s:#e8f1fa;--amber:#b7791f;--amber-s:#fdf4e3;--red:#c2412d;--red-s:#fbeae7;--green:#2f7d4f;--green-s:#e6f4ec}}
*{{box-sizing:border-box}}body{{margin:0;font:17px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}}
main{{max-width:860px;margin:0 auto;padding:28px 24px 60px}}h1{{font-size:32px;line-height:1.2;margin:8px 0}}h2{{font-size:24px;margin:48px 0 8px;padding-top:12px;border-top:1px solid var(--line)}}h3{{font-size:18px;margin:24px 0 4px}}
p{{margin:10px 0}}code{{font:14px ui-monospace,Menlo,monospace;background:#eef0f4;padding:1px 5px;border-radius:4px}}pre{{background:#1d2330;color:#e8ebf0;padding:14px 16px;border-radius:8px;overflow:auto;font:13.5px/1.5 ui-monospace,Menlo,monospace}}pre code{{background:none;color:inherit}}
.box{{border-radius:10px;padding:12px 18px;margin:16px 0;border:1px solid}}.box b.t{{display:block;font-size:12px;letter-spacing:.07em;text-transform:uppercase;margin-bottom:2px}}
.plain{{background:var(--blue-s);border-color:#c6dcf1}}.plain b.t{{color:var(--blue)}}.warn{{background:var(--amber-s);border-color:#f0d9a8}}.warn b.t{{color:var(--amber)}}.bad{{background:var(--red-s);border-color:#f0c4bc}}.bad b.t{{color:var(--red)}}.good{{background:var(--green-s);border-color:#bfe0cc}}.good b.t{{color:var(--green)}}
table{{border-collapse:collapse;width:100%;margin:14px 0;font-size:14.5px;background:#fff}}th,td{{border:1px solid var(--line);padding:6px 9px;text-align:left;vertical-align:top}}th{{background:#f1f3f7}}td.n,th.n{{text-align:right;font-variant-numeric:tabular-nums}}tr.key td{{background:#f4f8fc;font-weight:600}}
img{{max-width:100%;border:1px solid var(--line);border-radius:8px;background:#fff}}figcaption{{font-size:14px;color:var(--muted);margin-top:4px}}
</style></head><body><main>
<h1>Adding MISO: does a second market change the answer?</h1>
<p style="color:var(--muted);font-size:19px">An out-of-sample check using 11 MISO reactor trips from 2023 to 2025, run through the same method as the PJM study.</p>

<div class="box bad"><b class="t">Answer</b><b>No change.</b> Across {reg['n']} measured MISO trips the spread changed by {f2(reg['mean'])} $/MWh on average (median {f2(reg['median'])}). Only {reg['positive']} of {reg['n']} widened, and a permutation test gives p = {reg['perm_p']:.2f}. Pooling all {po['n']} trips from both markets gives a mean of {f2(po['mean'])} $/MWh (p = {po['perm_p']:.2f}).</div>

<h2>1. Why add MISO</h2>
<p>The PJM study has only 36 trips, so its confidence interval is wide. MISO is a separate regional grid operator (the "Midcontinent Independent System Operator", covering the Upper Midwest, Illinois, Missouri, Arkansas, Mississippi and Louisiana). It has its own reactors, its own day-ahead and real-time prices and its own weather. If trips moved prices for a general reason, MISO should show it too.</p>
<div class="box plain"><b class="t">Plain words</b>A result that shows up in two independent markets is far more believable than one market alone. A result that shows up in neither is a stronger "no". It also helps with the project's <b>rare-event problem</b>: more trips means a tighter confidence interval.</div>

<h2>2. How the MISO data was collected</h2>
<ol>
<li><b>Which reactors:</b> NRC's scram workbook lists every reactor trip since 2011. I kept the plants the repo's own PJM ledger maps to MISO (plus Prairie Island and Monticello in Minnesota), from 2023-01-01 onward. That gave {len(trips)} candidate trips between Jan 2023 and Apr 2025. The workbook ends at 2025-05-12.</li>
<li><b>Exact timing:</b> for each candidate I fetched the official NRC event notice and read the event time, the time NRC was notified, the power level when it tripped, and whether it was automatic or manual.</li>
<li><b>The same filter as PJM:</b> keep only trips that began at <b>90% power or more</b>. {int((~trips.eligible).sum())} candidates were excluded (they began between 23% and 86% power). {int(trips.eligible.sum())} remain. I read the notice text of the two eligible manual scrams (Waterford 2024-03-16 and Grand Gulf 2024-11-10); both were caused by equipment problems, not planned.</li>
<li><b>Prices:</b> MISO publishes free daily files of hourly day-ahead ("ex post") and real-time ("final") prices. I downloaded only the 218 days the method needs (each trip's window plus the same hours 1 to 4 weeks either side) and kept the <b>8 MISO trading hubs</b> (Arkansas, Illinois, Indiana, Louisiana, Michigan, Minnesota, Mississippi, Texas). The "MISO price" is their simple average, and the spread is real-time minus day-ahead, exactly as for PJM.</li>
</ol>
<div class="box plain"><b class="t">Plain words</b>A <b>hub</b> is a standard trading point whose price represents a whole area. MISO's files also label hundreds of individual nodes "Hub", so I used only the eight whose names end in <code>.HUB</code>. A cheap sanity check: the average real-time price over the data is about $27/MWh, in line with MISO's typical range.</div>
<div class="box warn"><b class="t">Time of observation vs. time of publication</b>
<p>MISO trips give a real number for the delay problem. The NRC was notified a median of <b>{lag['median']:.1f} hours</b> after the trip (range {lag['min']:.1f} to {lag['max']:.1f} hours). Anyone acting on the news was therefore at least a few hours late, before counting how long the notice takes to reach the public. Section 5 tests this directly.</p>
<p><b>Correction to my earlier material:</b> I said NRC notice pages are "often dated the next day". That came from the links in the NRC workbook, which turn out to be unreliable: the actual notices sit on the report page for the event date. What I can state is the NRC notification delay above. The time a notice becomes <i>publicly visible</i> is still unverified.</p></div>

<h2>3. The trips</h2>
<table><tr><th>Plant, unit</th><th>Trip time (UTC)</th><th>Type</th><th class="n">Power</th><th class="n">NRC notified after (h)</th><th>Status</th><th class="n">Spread change</th><th class="n">RT price change</th></tr>{rows}</table>
<p style="font-size:14px;color:var(--muted)">Changes are in $/MWh, adjusted against the same hours in nearby normal weeks, using the MISO 8-hub average price. One eligible trip (Waterford, 2024-03-22) was dropped by the estimator's rule because Fermi's candidate trip, which was excluded for starting at 23% power, fell within a day.</p>

<h2>4. Results</h2>
<table><tr><th>Sample</th><th class="n">Trips</th><th class="n">Mean</th><th class="n">Median</th><th class="n">Widened</th><th>95% CI (mean)</th><th class="n">Permutation p</th></tr>
<tr><td>MISO, 8-hub average</td><td class="n">{reg['n']}</td><td class="n">{f2(reg['mean'])}</td><td class="n">{f2(reg['median'])}</td><td class="n">{reg['positive']}</td><td>{ci(reg)}</td><td class="n">{reg['perm_p']:.2f}</td></tr>
<tr><td>MISO, plant's nearest hub</td><td class="n">{nh['n']}</td><td class="n">{f2(nh['mean'])}</td><td class="n">{f2(nh['median'])}</td><td class="n">{nh['positive']}</td><td>{ci(nh)}</td><td class="n">{nh['perm_p']:.2f}</td></tr>
<tr><td>PJM (storm trip excluded)</td><td class="n">{pj['n']}</td><td class="n">{f2(pj['mean'])}</td><td class="n">{f2(pj['median'])}</td><td class="n">{pj['positive']}</td><td>{ci(pj)}</td><td class="n">{pj['perm_p']:.2f}</td></tr>
<tr class="key"><td>PJM + MISO pooled</td><td class="n">{po['n']}</td><td class="n">{f2(po['mean'])}</td><td class="n">{f2(po['median'])}</td><td class="n">{po['positive']}</td><td>{ci(po)}</td><td class="n">{po['perm_p']:.2f}</td></tr></table>
<figure><img src="{img}" alt="Spread change for PJM and MISO trips"><figcaption>Each dot is one trip. Both markets scatter around zero with medians below $1.</figcaption></figure>
<div class="box plain"><b class="t">How to read this</b>
<ul><li><b>MISO alone:</b> 4 of 11 trips widened the spread, so the typical trip did not. The mean is pulled slightly up by two Minnesota trips (+$8.6 and +$9.4), while the median sits just below zero.</li>
<li><b>Nearest hub:</b> pricing each trip at its own plant's hub (for instance Louisiana for Waterford) is a more local test, and it is no different (p = {nh['perm_p']:.2f}).</li>
<li><b>Pooled (47 trips):</b> the confidence interval narrows from about ±$8.5 (PJM alone) to {ci(po)}. We can now rule out averages above roughly $6 to $7, a modest improvement from adding 11 trips.</li>
<li><b>Real-time price alone:</b> MISO mean {f2(rt['mean'])}, median {f2(rt['median'])}, {rt['positive']} of {rt['n']} up (p = {rt['perm_p']:.2f}). Pooled with PJM: mean {f2(por['mean'])} (p = {por['perm_p']:.2f}).</li></ul></div>

<h2>5. What if you act late? (delay test, MISO)</h2>
<table><tr><th class="n">Delay</th><th class="n">Spread mean</th><th class="n">Spread median</th><th class="n">RT mean</th><th class="n">RT median</th><th class="n">RT up</th><th class="n">RT p</th></tr>{lagrows}</table>
<p>The bottom row delays each trip by its own NRC notification time (rounded up to the next hour), which is the most realistic entry point available in the data.</p>
<div class="box plain"><b class="t">Reading it</b>No delay gives a significant result. The spread mean jumps to about +$8 to +$10 at 3 hours and beyond, but the median stays below $1. One trip causes it: Waterford 3 on 2024-06-16 (+$99 at a 3-hour delay, +$110 at 6 hours). Without it, the 3-hour mean is about +$0.4 and the 6-hour mean is about 0. The delayed window lands on a large price move that day, and I haven't investigated its cause. Real-time medians are mildly positive (+$1 to +$2) at 1 to 6 hours of delay, similar to what the PJM data hinted. With 11 trips and 7 tests, neither market shows anything reliable.</div>

<h2>6. What this changes</h2>
<table><tr><th>Question</th><th>Before MISO</th><th>After MISO</th></tr>
<tr><td>Do trips widen the spread?</td><td>No detectable effect, 36 trips</td><td>Still none, 47 trips across two markets</td></tr>
<tr><td>Could it be a PJM quirk?</td><td>Possible</td><td>MISO shows the same thing, so it is less likely</td></tr>
<tr><td>Largest average effect we can't rule out</td><td>about $8 to $9/MWh</td><td>about $6 to $7/MWh</td></tr>
<tr><td>Time to learn of a trip</td><td>Unknown</td><td>NRC notified in about {lag['median']:.0f} hours (median)</td></tr></table>

<h2>7. Limits (be upfront about these)</h2>
<ul>
<li><b>Only 11 MISO trips.</b> The MISO result alone is weak evidence of "no effect". Its confidence interval is {ci(reg)} for the average. The value is in the agreement with PJM.</li>
<li><b>No weather or load matching for MISO.</b> The PJM study checks that comparison weeks had similar temperature and demand. I didn't build MISO weather or load data, so the MISO comparison uses only the nearby-weeks control.</li>
<li><b>No placebo test for MISO.</b> It would need price data for hundreds of random days. The PJM placebo shows typical noise, but MISO's scale may differ.</li>
<li><b>Simple price choice.</b> The 8-hub average is not the price at each plant. The nearest-hub check helps but is still a hub, not the plant's own node.</li>
<li><b>Different years.</b> MISO covers 2023 to 2025, PJM 2018 to 2023, so the two periods overlap only in 2023.</li>
<li><b>Same reviewer caveat as PJM.</b> I applied the repo's rule myself using the notice's stated power level and read the manual scrams. Nobody else has reviewed these 20 candidates, so checking a sample is advisable.</li>
<li><b>Dec 2022 storm analogue:</b> MISO's data begins after that storm, so it cannot test the grid-stress question that remains open for PJM.</li>
</ul>

<h2>8. Reproduce</h2>
<pre><code>python research/miso_collect.py     # NRC notices and MISO hub prices (cached under data/raw/miso)
python research/miso_study.py       # estimator, tests, delays, pooled with PJM
python research/make_figures.py     # slide figures
python research/make_miso_html.py   # this page</code></pre>
<p>Data: <code>data/curated/miso/trips.csv</code> and <code>hubs_hourly.csv</code>. Results: <code>reports/miso_study.json</code>. The estimator is the PJM study's own function, unchanged.</p>
</main></body></html>"""
(ROOT / "reports/miso_analysis.html").write_text(html)
print("wrote reports/miso_analysis.html", len(html))
