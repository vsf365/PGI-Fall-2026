# Momentum experiment

Run from the repository root after installing the project's Python packages:

```powershell
python -m strat.momentum.collect_prices
python -m strat.momentum.collect_factors
python -m strat.momentum.study
python -m strat.momentum.damage
python -m unittest strat.momentum.test_study -v
```

The first two commands need network access and pin raw Yahoo/yfinance and
Kenneth French factor snapshots under ignored `data/raw/`. The tracked
manifests in `data/manifests/` identify each snapshot by SHA-256. The study
and damage commands read those pinned snapshots offline. If the data vendors
revise history, a fresh download can produce different results; retain the
manifest and source vintage when comparing runs.

`config.json` freezes the 19-symbol research basket, five candidate rules,
training/validation split, and base cost. The [report](output/report.md)
explains the execution assumptions and why the apparent full-holdout return
does not establish alpha.
