import asyncio
import gzip
import json

import pytest
from conftest import OFFICIAL_WS_AGGTRADE
from websockets.asyncio.server import serve

from stopwatch.record import (
    GapTracker,
    HourlyWriter,
    LatencyStats,
    build_stream_url,
    parse_message,
    record,
)


def test_stream_url_follows_documented_shape():
    assert build_stream_url("wss://data-stream.binance.vision/", ["BTCUSDT", "ethusdt"]) == (
        "wss://data-stream.binance.vision/stream?streams=btcusdt@aggTrade/ethusdt@aggTrade"
    )


def test_parse_official_payload_raw_and_wrapped():
    etype, d = parse_message(OFFICIAL_WS_AGGTRADE)
    assert etype == "aggTrade" and d["a"] == 12345 and d["m"] is True
    wrapped = '{"stream":"bnbbtc@aggTrade","data":' + OFFICIAL_WS_AGGTRADE + "}"
    assert parse_message(wrapped)[1]["s"] == "BNBBTC"


def test_gap_tracker_counts_missing_ids():
    g = GapTracker()
    assert [g.update("X", i) for i in (10, 11, 14, 15)] == [0, 0, 2, 0]
    assert g.missed == {"X": 2} and g.events == 1


def test_latency_percentiles():
    s = LatencyStats()
    for v in range(1, 101):
        s.add(v, 0)
    out = s.summary()
    assert out["n"] == 100 and out["p50_ms"] == pytest.approx(50, abs=1) and out["max_ms"] == 100


def test_hourly_writer_rotates_and_gzips(tmp_path):
    w = HourlyWriter(tmp_path)
    w.write("X", 1_700_000_000 * 10**9, {"a": 1})
    w.write("X", (1_700_000_000 + 3600) * 10**9, {"a": 2})
    w.close()
    files = sorted((tmp_path / "X").glob("*.jsonl.gz"))
    assert len(files) == 2
    assert json.loads(gzip.open(files[0], "rt").read())["a"] == 1


def test_record_against_a_local_server_with_one_gap(tmp_path):
    """TOY server replays the official payload with ids 12345, 12346, 12348 (one id missing)."""
    base = json.loads(OFFICIAL_WS_AGGTRADE)

    async def handler(ws):
        for a in (12345, 12346, 12348):
            await ws.send(json.dumps({"stream": "bnbbtc@aggTrade", "data": {**base, "a": a}}))
        await asyncio.sleep(5)

    async def run():
        async with serve(handler, "127.0.0.1", 0) as srv:
            port = srv.sockets[0].getsockname()[1]
            return await record(
                ["bnbbtc"], tmp_path, endpoint=f"ws://127.0.0.1:{port}", max_seconds=1.5
            )

    summary = asyncio.run(run())
    assert summary["missed_ids"] == {"BNBBTC": 1} and summary["gap_events"] == 1
    rows = [
        json.loads(line)
        for f in (tmp_path / "BNBBTC").glob("*.jsonl.gz")
        for line in gzip.open(f, "rt")
    ]
    assert [r["a"] for r in rows] == [12345, 12346, 12348]
    assert rows[0]["p"] == "0.001" and rows[0]["m"] is True
