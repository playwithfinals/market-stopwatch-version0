"""Cut small windows of trades around each instant out of the big daily files.

Each daily zip is streamed once; only +-pad seconds around the instants of that day are kept
(as tiny Parquet files). The big zip can then be deleted: the manifest keeps its sha256.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from pathlib import Path

import pandas as pd

from .config import BASE_URL, CHOICES, daily_path
from .events import Instant
from .fetch import fetch_one
from .readers import iter_aggtrade_chunks


def slice_day(
    zip_path: Path, day: date, instants: list[Instant], pad_s: int
) -> dict[str, pd.DataFrame]:
    pad = pd.Timedelta(seconds=pad_s)
    spans = {i.id: (i.ts - pad, i.ts + pad) for i in instants}
    parts: dict[str, list[pd.DataFrame]] = defaultdict(list)
    for chunk in iter_aggtrade_chunks(zip_path, day):
        for iid, (lo, hi) in spans.items():
            m = (chunk["ts"] >= lo) & (chunk["ts"] < hi)
            if m.any():
                parts[iid].append(chunk.loc[m])
    return {
        iid: pd.concat(parts[iid], ignore_index=True)
        if iid in parts
        else pd.DataFrame(columns=["agg_id", "price", "qty", "ts", "buyer_is_maker"])
        for iid in spans
    }


def window_path(windows_dir: Path, symbol: str, instant_id: str) -> Path:
    return windows_dir / symbol.upper() / f"{instant_id}.parquet"


def plan_days(instants: list[Instant]) -> list[date]:
    return sorted({i.utc_day for i in instants})


def collect(
    symbol: str,
    instants: list[Instant],
    raw_dir: Path,
    windows_dir: Path,
    *,
    keep_raw: bool = False,
    base_url: str = BASE_URL,
    pad_s: int = CHOICES.slice_pad_s,
    pause_s: float = CHOICES.request_pause_s,
) -> dict[str, int]:
    """For every needed UTC day: fetch (checksum-verified) -> slice -> save windows -> drop zip."""
    import time

    import requests

    by_day: dict[date, list[Instant]] = defaultdict(list)
    for i in instants:
        by_day[i.utc_day].append(i)
    stats = {"days_done": 0, "days_skipped": 0, "days_missing": 0, "windows": 0}
    with requests.Session() as session:
        for day in sorted(by_day):
            todo = [i for i in by_day[day] if not window_path(windows_dir, symbol, i.id).exists()]
            if not todo:
                stats["days_skipped"] += 1
                continue
            rel = daily_path(symbol, day)
            res = fetch_one(rel, raw_dir, base_url=base_url, session=session)
            print(f"[{res.status:10}] {rel}")
            if res.status == "missing":
                stats["days_missing"] += 1
                continue
            zip_path = raw_dir / rel
            for iid, df in slice_day(zip_path, day, todo, pad_s).items():
                out = window_path(windows_dir, symbol, iid)
                out.parent.mkdir(parents=True, exist_ok=True)
                df.to_parquet(out, index=False)
                stats["windows"] += 1
            if not keep_raw:
                zip_path.unlink(missing_ok=True)
                zip_path.with_name(zip_path.name + ".CHECKSUM").unlink(missing_ok=True)
            stats["days_done"] += 1
            if res.status == "downloaded":
                time.sleep(pause_s)
    return stats
