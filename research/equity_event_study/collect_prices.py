"""Collect daily stock/benchmark prices for the dated reactor-equity map.

Yahoo prices are an exploratory outcome source. The raw snapshot stays under
data/raw because its current adjusted close can change after corporate actions.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import pandas as pd
import yfinance as yf


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "data/raw/equity-prices"
START = "2018-01-01"
END_EXCLUSIVE = "2024-02-01"
SYMBOLS = {
    "EXC": "EXC", "CEG": "CEG", "PEG": "PEG", "BRK.B": "BRK-B",
    "AEP": "AEP", "D": "D", "TLNE": "TLN", "SPY": "SPY", "XLU": "XLU",
}
FIRST_TRADING_DATE = {"CEG": "2022-02-02", "TLNE": "2023-06-23"}


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    yf.set_tz_cache_location(str((OUTPUT / "yf-cache").resolve()))
    frames = []
    coverage = {}
    for historical_symbol, query_symbol in SYMBOLS.items():
        frame = yf.Ticker(query_symbol).history(
            start=START, end=END_EXCLUSIVE, interval="1d", auto_adjust=False,
            actions=True, timeout=20, raise_errors=True,
        )
        if frame.empty or "Adj Close" not in frame:
            raise ValueError(f"No adjusted daily history for {historical_symbol} ({query_symbol})")
        dates = pd.Index(frame.index.date).astype(str)
        if dates.has_duplicates:
            raise ValueError(f"Duplicate daily bars for {historical_symbol}")
        result = pd.DataFrame({
            "date": dates, "historical_symbol": historical_symbol,
            "query_symbol": query_symbol,
            "close": frame["Close"].to_numpy(dtype=float),
            "adj_close": frame["Adj Close"].to_numpy(dtype=float),
            "volume": frame["Volume"].to_numpy(dtype=float),
            "dividends": frame["Dividends"].to_numpy(dtype=float),
            "stock_splits": frame["Stock Splits"].to_numpy(dtype=float),
        })
        if historical_symbol in FIRST_TRADING_DATE:
            result = result.loc[result.date.ge(FIRST_TRADING_DATE[historical_symbol])].copy()
        if result.empty:
            raise ValueError(f"No bars on or after first trading date for {historical_symbol}")
        frames.append(result)
        coverage[historical_symbol] = {
            "query_symbol": query_symbol, "bars": len(result),
            "first_date": result.date.iloc[0], "last_date": result.date.iloc[-1],
        }
        print(f"{historical_symbol}: {len(result)} bars ({result.date.iloc[0]} to {result.date.iloc[-1]})", flush=True)
    prices = pd.concat(frames, ignore_index=True)
    price_path = OUTPUT / "yfinance_daily.csv"
    prices.to_csv(price_path, index=False)
    digest = hashlib.sha256(price_path.read_bytes()).hexdigest()
    snapshot_path = OUTPUT / "snapshots" / f"{digest}.csv"
    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    if not snapshot_path.exists():
        snapshot_path.write_bytes(price_path.read_bytes())
    manifest = {
        "source": "Yahoo Finance daily history through yfinance",
        "yfinance_version": yf.__version__,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "start_inclusive": START, "end_exclusive": END_EXCLUSIVE,
        "auto_adjust": False, "actions": True,
        "adjusted_close_is_retrieval_vintage": True,
        "symbol_alias_note": "2023 OTC TLNE history is queried under successor symbol TLN; verify against contemporaneous TLNE records before using that event.",
        "first_trading_date_floor": FIRST_TRADING_DATE,
        "coverage": coverage,
        "snapshot_path": str(snapshot_path.relative_to(ROOT)).replace("\\", "/"),
        "sha256": digest,
    }
    (OUTPUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {price_path}", flush=True)


if __name__ == "__main__":
    main()
