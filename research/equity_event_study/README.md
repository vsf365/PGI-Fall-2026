# Reactor outage to equity returns

This study joins the reviewed unplanned reactor-trip universe to its dated
public-company mapping, the pinned NRC Event Notification Report pages, and
daily Yahoo Finance price history. Read
[`data/curated/equity-event-study/report.md`](../../data/curated/equity-event-study/report.md)
before interpreting the returns. The notice's Notification Time is when the
licensee informed the NRC, not a verified public release time.

## Rebuild from the pinned inputs

From the repository root, with the project environment activated:

```powershell
python -m research.equity_event_study.audit_exelon_notices
python -m research.equity_event_study.build_notices_other
python -m research.equity_event_study.assemble_notices
python -m research.equity_event_study.study
python -m research.equity_event_study.diagnose_xlu
```

The notice audit scripts read the pinned NRC HTML and source manifests under
`data/raw/trip-response/{development,validation}`. The study reads the immutable
price snapshot named in `data/raw/equity-prices/manifest.json` and checks its
SHA-256 before calculating returns. The snapshot is under ignored `data/raw`.

To fetch a new price vintage, run:

```powershell
python -m research.equity_event_study.collect_prices
```

That command needs internet access and `yfinance`. It overwrites the convenient
`yfinance_daily.csv` and manifest, but also saves the new content by hash in
`data/raw/equity-prices/snapshots/`. A new vintage can revise adjusted closes;
save the manifest and snapshot together when sharing results.

## Outputs

- `notices_exelon.csv` and `notices_other.csv`: source-by-source notice audits.
- `data/curated/equity-event-study/notices.csv`: combined timing evidence.
- `data/curated/equity-event-study/issuer_event_returns.csv`: one row per
  mapped outage and public ticker, with all daily windows and source links.
- `data/curated/equity-event-study/summary.json`: event-equal summaries,
  bootstrap intervals, and matched-day placebo calculations.
- `data/curated/equity-event-study/report.md`: interpretation and limits.
- `data/curated/equity-event-study/xlu_investigation.md`: notification-time
  evidence, the 40-trip selection funnel, and XLU robustness diagnostics.
