"""Pin adjusted daily OHLCV for the predeclared owner-stock momentum basket."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import pandas as pd
import yfinance as yf


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RAW = ROOT / "data/raw/momentum-equities"
MANIFEST = ROOT / "data/manifests/momentum_equities.json"


def main() -> None:
    config_path = HERE / "config.json"
    config_bytes = config_path.read_bytes()
    config = json.loads(config_bytes)
    RAW.mkdir(parents=True, exist_ok=True)
    yf.set_tz_cache_location(str((RAW / "yf-cache").resolve()))
    symbols = sorted(set(config["symbols"] + config["benchmarks"]))
    rows = []
    coverage = {}
    for symbol in symbols:
        query = config["data_aliases"].get(symbol, symbol)
        try:
            bars = yf.Ticker(query).history(
                start=config["start"], end=config["end_exclusive"], interval="1d",
                auto_adjust=True, actions=False, timeout=25, raise_errors=True,
            )
            if bars.empty:
                raise ValueError("empty history")
            dates = pd.Index(bars.index.date).astype(str)
            if dates.has_duplicates:
                raise ValueError("duplicate sessions")
            frame = pd.DataFrame({
                "date": dates, "symbol": symbol, "query_symbol": query,
                "adj_open": bars.Open.to_numpy(float),
                "adj_close": bars.Close.to_numpy(float),
                "volume": bars.Volume.to_numpy(float),
            })
            if symbol in config["first_eligible_dates"]:
                frame = frame.loc[frame.date.ge(config["first_eligible_dates"][symbol])]
            if frame.empty:
                raise ValueError("no bars after first eligible trading date")
            if frame[["adj_open", "adj_close"]].isna().any().any() or frame[["adj_open", "adj_close"]].le(0).any().any():
                raise ValueError("invalid adjusted price")
            rows.append(frame)
            coverage[symbol] = {"query_symbol": query, "status": "downloaded",
                                "bars": len(frame), "first_date": frame.date.iloc[0],
                                "last_date": frame.date.iloc[-1]}
            print(symbol, len(frame), flush=True)
        except Exception as exc:
            coverage[symbol] = {"query_symbol": query, "status": "unavailable",
                                "reason": f"{type(exc).__name__}: {str(exc)[:180]}"}
            print(symbol, "UNAVAILABLE", coverage[symbol]["reason"], flush=True)
    missing_benchmarks = set(config["benchmarks"]) - {f.symbol.iloc[0] for f in rows}
    if missing_benchmarks:
        raise ValueError(f"Missing benchmarks: {sorted(missing_benchmarks)}")
    prices = pd.concat(rows, ignore_index=True).sort_values(["date", "symbol"])
    csv = prices.to_csv(index=False).encode("utf-8")
    sha = hashlib.sha256(csv).hexdigest()
    snapshot = RAW / "snapshots" / f"{sha}.csv"
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    if not snapshot.exists():
        snapshot.write_bytes(csv)
    manifest = {
        "source": "Yahoo Finance via yfinance", "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "yfinance_version": yf.__version__, "config_sha256": hashlib.sha256(config_bytes).hexdigest(),
        "snapshot_path": snapshot.relative_to(ROOT).as_posix(), "sha256": sha,
        "adjustment": "yfinance auto_adjust=True retrieval vintage; adjusted open/close include subsequent corporate actions",
        "aliases": config["data_aliases"],
        "first_eligible_dates": config["first_eligible_dates"],
        "first_eligible_sources": config["first_eligible_sources"],
        "coverage": coverage,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("saved", len(prices), "bars", sha, flush=True)


if __name__ == "__main__":
    main()
