"""Receipts for the recorder: compare what we captured live with the official daily archive."""

from __future__ import annotations

import gzip
import json
from datetime import date
from pathlib import Path

import pandas as pd

from .config import daily_path
from .readers import iter_aggtrade_chunks


def load_live(live_dir: Path, symbol: str) -> pd.DataFrame:
    rows = []
    for p in sorted((live_dir / symbol.upper()).glob("*.jsonl.gz")):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            rows += [json.loads(line) for line in f if line.strip()]
    if not rows:
        raise FileNotFoundError(f"no live files for {symbol} in {live_dir}")
    df = pd.DataFrame(rows)
    df["p"] = df["p"].astype("float64")
    df["q"] = df["q"].astype("float64")
    return df.drop_duplicates("a").sort_values("a", ignore_index=True)


def compare_live_to_archive(live: pd.DataFrame, raw_dir: Path, symbol: str, day: date) -> dict:
    """Join on aggregate trade ID. Only ids inside the live window are judged for 'missing'."""
    arch_zip = raw_dir / daily_path(symbol, day)
    arch = pd.concat(list(iter_aggtrade_chunks(arch_zip, day)), ignore_index=True)
    lo, hi = int(live["a"].min()), int(live["a"].max())
    window = arch[(arch.agg_id >= lo) & (arch.agg_id <= hi)]
    j = live.merge(window, left_on="a", right_on="agg_id", how="inner")
    t_ms_arch = j["ts"].astype("int64") // 1_000_000  # ns -> ms
    return {
        "live_rows": len(live),
        "archive_rows_in_live_window": len(window),
        "matched": len(j),
        "live_missing_from_archive": int(len(live) - len(j)),
        "archive_missing_from_live": int(len(window) - len(j)),
        "price_mismatch": int((j["p"] != j["price"]).sum()),
        "qty_mismatch": int((j["q"] != j["qty"]).sum()),
        "maker_flag_mismatch": int((j["m"].astype(bool) != j["buyer_is_maker"]).sum()),
        "time_mismatch_ms": int((j["T"].astype("int64") != t_ms_arch).sum()),
    }
