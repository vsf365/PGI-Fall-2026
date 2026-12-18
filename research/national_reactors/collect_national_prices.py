"""Collect daily national ticker outcomes, recording missing histories."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/raw/national-equity-prices"
CURATED = ROOT / "data/curated/national-reactors"
ALIASES = {"BRK.B": "BRK-B", "EDF": "EDF.PA", "PNM": "TXNM", "TLNE": "TLN"}
PNM_RENAME_SOURCE = "https://www.sec.gov/Archives/edgar/data/1108426/000110842624000082/txnm08052024ex991.htm"
START, END = "2018-01-01", "2024-02-01"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    yf.set_tz_cache_location(str((OUT / "yf-cache").resolve()))
    ticker_map = pd.read_csv(CURATED / "owner_ticker_research.csv", keep_default_na=False)
    symbols = sorted(set(ticker_map.ticker) - {""} | {"SPY", "XLU"})
    frames, coverage = [], {}
    for symbol in symbols:
        if symbol == "EE":
            coverage[symbol] = {"query_symbol": "EE", "status": "unavailable",
                                "reason": "Historical El Paso Electric EE delisted in 2020; Yahoo EE is a different issuer listed in 2022"}
            print(symbol, "UNAVAILABLE", coverage[symbol]["reason"], flush=True)
            continue
        query = ALIASES.get(symbol, symbol)
        try:
            raw = yf.Ticker(query).history(start=START, end=END, interval="1d",
                                           auto_adjust=False, actions=True,
                                           timeout=25, raise_errors=True)
            if raw.empty or "Adj Close" not in raw:
                raise ValueError("empty adjusted-close history")
            days = pd.Index(raw.index.date).astype(str)
            if days.has_duplicates:
                raise ValueError("duplicate daily bar")
            frame = pd.DataFrame({
                "date": days, "ticker": symbol, "query_symbol": query,
                "adj_close": raw["Adj Close"].to_numpy(dtype=float),
                "volume": raw["Volume"].to_numpy(dtype=float),
            })
            if symbol == "CEG":
                frame = frame.loc[frame.date.ge("2022-02-02")]
            if symbol == "TLNE":
                frame = frame.loc[frame.date.ge("2023-06-23")]
            if frame.empty or frame.adj_close.isna().any() or frame.adj_close.le(0).any():
                raise ValueError("invalid adjusted-close history")
            frames.append(frame)
            coverage[symbol] = {"query_symbol": query, "bars": len(frame),
                                "first_date": frame.date.iloc[0], "last_date": frame.date.iloc[-1],
                                "status": "downloaded"}
            print(symbol, len(frame), flush=True)
        except Exception as exc:
            coverage[symbol] = {"query_symbol": query, "status": "unavailable",
                                "reason": f"{type(exc).__name__}: {str(exc)[:180]}"}
            print(symbol, "UNAVAILABLE", coverage[symbol]["reason"], flush=True)
    if "SPY" not in {f.ticker.iloc[0] for f in frames}:
        raise ValueError("SPY benchmark unavailable")
    prices = pd.concat(frames, ignore_index=True).sort_values(["date", "ticker"])
    path = OUT / "daily.csv"
    prices.to_csv(path, index=False)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    snapshot = OUT / "snapshots" / f"{digest}.csv"
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    if not snapshot.exists():
        snapshot.write_bytes(path.read_bytes())
    manifest = {"source": "Yahoo Finance via yfinance", "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "yfinance_version": yf.__version__, "start": START, "end_exclusive": END,
                "adjusted_close_is_retrieval_vintage": True, "historical_aliases": ALIASES,
                "alias_sources": {"PNM": PNM_RENAME_SOURCE},
                "excluded_reused_symbols": ["EE"],
                "snapshot_path": snapshot.relative_to(ROOT).as_posix(), "sha256": digest,
                "coverage": coverage}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    tracked_manifest = ROOT / "data/manifests/national_equity_prices.json"
    tracked_manifest.parent.mkdir(parents=True, exist_ok=True)
    tracked_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (CURATED / "national_price_coverage.json").write_text(json.dumps(coverage, indent=2) + "\n", encoding="utf-8")
    print("saved", len(prices), "bars", digest, flush=True)


if __name__ == "__main__":
    main()
