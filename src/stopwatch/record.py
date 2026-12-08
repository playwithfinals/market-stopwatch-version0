"""Optional live recorder: Binance Spot aggTrade stream -> hourly gzip JSONL, with receipts.

Facts used (official WebSocket Streams doc): combined streams at /stream?streams=a/b,
symbols lowercase, aggTrade payload fields, 24h connection limit, `serverShutdown` event,
`wss://data-stream.binance.vision` serves market data only, 5 incoming msgs/sec limit.
We send nothing except what the library needs: the server pings, the library pongs.
"""

from __future__ import annotations

import asyncio
import gzip
import json
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

# Official doc: market-data-only endpoint.
DEFAULT_ENDPOINT = "wss://data-stream.binance.vision"
# CHOICE: reconnect before the documented 24h limit.
RECONNECT_AFTER_S = 23 * 3600
# CHOICE: backoff bounds for reconnect attempts.
BACKOFF_START_S, BACKOFF_MAX_S = 1.0, 60.0


def build_stream_url(endpoint: str, symbols: list[str]) -> str:
    streams = "/".join(f"{s.lower()}@aggTrade" for s in symbols)
    return f"{endpoint.rstrip('/')}/stream?streams={streams}"


@dataclass
class GapTracker:
    """Counts missing aggregate trade IDs per symbol (IDs are expected to be consecutive;
    whether they truly are is MEASURED here, not assumed)."""

    last: dict[str, int] = field(default_factory=dict)
    missed: dict[str, int] = field(default_factory=dict)
    events: int = 0

    def update(self, symbol: str, agg_id: int) -> int:
        prev = self.last.get(symbol)
        self.last[symbol] = agg_id
        if prev is None:
            return 0
        jump = agg_id - prev - 1
        if jump > 0:
            self.missed[symbol] = self.missed.get(symbol, 0) + jump
            self.events += 1
            return jump
        return 0


@dataclass
class LatencyStats:
    """recv_ms - event_time_ms. Only meaningful if this machine's clock is NTP-synced."""

    samples: list[float] = field(default_factory=list)

    def add(self, recv_ms: float, event_ms: float) -> None:
        self.samples.append(recv_ms - event_ms)

    def summary(self) -> dict[str, float] | None:
        if not self.samples:
            return None
        s = sorted(self.samples)
        q = lambda p: s[min(len(s) - 1, int(p * (len(s) - 1)))]
        return {"n": len(s), "p50_ms": q(0.50), "p99_ms": q(0.99), "max_ms": s[-1]}


class HourlyWriter:
    """One gzip JSONL file per symbol per UTC hour (by local receive time)."""

    def __init__(self, root: Path):
        self.root = root
        self._open: dict[tuple[str, str], gzip.GzipFile] = {}

    def write(self, symbol: str, recv_ns: int, record: dict) -> None:
        hour = datetime.fromtimestamp(recv_ns / 1e9, tz=UTC).strftime("%Y-%m-%dT%H")
        key = (symbol, hour)
        if key not in self._open:
            for k in [k for k in self._open if k[0] == symbol]:
                self._open.pop(k).close()
            path = self.root / symbol / f"{hour}.jsonl.gz"
            path.parent.mkdir(parents=True, exist_ok=True)
            self._open[key] = gzip.open(path, "at", encoding="utf-8")  # type: ignore[assignment]  # noqa: SIM115
        self._open[key].write(json.dumps(record, separators=(",", ":")) + "\n")

    def close(self) -> None:
        for f in self._open.values():
            f.close()
        self._open.clear()


def parse_message(raw: str) -> tuple[str, dict] | None:
    """Combined-stream wrapper -> (event type, payload). Unknown shapes are ignored, not guessed."""
    msg = json.loads(raw)
    data = msg.get("data", msg)
    if not isinstance(data, dict):
        return None
    return data.get("e", ""), data


async def _session(
    url: str, writer: HourlyWriter, gaps: GapTracker, lat: LatencyStats, deadline: float | None
) -> str:
    """One connection. Returns why it ended: 'deadline' | 'shutdown' | 'timeout' | 'closed'."""
    start = time.monotonic()
    async with connect(url, ping_interval=None, max_size=2**20) as ws:
        while True:
            now = time.monotonic()
            if deadline is not None and now >= deadline:
                return "deadline"
            if now - start >= RECONNECT_AFTER_S:
                return "timeout"
            limit = min(
                [
                    x
                    for x in (deadline and deadline - now, RECONNECT_AFTER_S - (now - start), 30.0)
                    if x is not None
                ]
            )
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=max(limit, 0.05))
            except TimeoutError:
                continue
            recv_ns = time.time_ns()
            parsed = parse_message(raw)
            if parsed is None:
                continue
            etype, d = parsed
            if etype == "serverShutdown":
                return "shutdown"
            if etype != "aggTrade":
                continue
            gaps.update(d["s"], int(d["a"]))
            lat.add(recv_ns / 1e6, float(d["E"]))
            writer.write(
                d["s"],
                recv_ns,
                {
                    "recv_ns": recv_ns,
                    "E": d["E"],
                    "T": d["T"],
                    "s": d["s"],
                    "a": d["a"],
                    "p": d["p"],
                    "q": d["q"],
                    "f": d["f"],
                    "l": d["l"],
                    "m": d["m"],
                },
            )


async def record(
    symbols: list[str],
    out_dir: Path,
    *,
    endpoint: str = DEFAULT_ENDPOINT,
    max_seconds: float | None = None,
) -> dict:
    url = build_stream_url(endpoint, symbols)
    writer, gaps, lat = HourlyWriter(out_dir), GapTracker(), LatencyStats()
    deadline = time.monotonic() + max_seconds if max_seconds else None
    backoff, reconnects, reasons = BACKOFF_START_S, 0, []
    try:
        while True:
            try:
                why = await _session(url, writer, gaps, lat, deadline)
                backoff = BACKOFF_START_S
            except (ConnectionClosed, OSError) as exc:
                why = f"error:{type(exc).__name__}"
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, BACKOFF_MAX_S)
            reasons.append(why)
            if why == "deadline" or (deadline and time.monotonic() >= deadline):
                break
            reconnects += 1
    finally:
        writer.close()
    return {
        "url": url,
        "reconnects": reconnects,
        "end_reasons": reasons,
        "missed_ids": gaps.missed,
        "gap_events": gaps.events,
        "latency": lat.summary(),
    }
