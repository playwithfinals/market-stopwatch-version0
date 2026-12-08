"""Command line: plan -> collect -> analyze -> paper (+ verify-events, record, verify-live)."""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import UTC, date, datetime
from pathlib import Path

import requests

from .config import CHOICES, daily_path
from .curves import run_analysis
from .events import build_instants, load_events, verify_event_source
from .fetch import head_size
from .paper import write_paper
from .record import DEFAULT_ENDPOINT, record
from .report import write_report
from .verify import compare_live_to_archive, load_live
from .windows import collect, plan_days


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--symbol", default="BTCUSDT")
    p.add_argument("--start", type=_d, help="first release date to include (YYYY-MM-DD)")
    p.add_argument("--end", type=_d, help="last release date to include (YYYY-MM-DD)")
    p.add_argument(
        "--weeks",
        type=int,
        nargs="+",
        default=list(CHOICES.placebo_weeks),
        help="twin-day offsets in weeks, e.g. -1 1 (default) or -2 -1 1 2",
    )
    p.add_argument(
        "--include-scheduled",
        action="store_true",
        help="also use releases that are scheduled but not yet confirmed",
    )
    p.add_argument(
        "--as-of",
        type=_d,
        default=datetime.now(UTC).date(),
        help="twin days on/after this date are skipped (default: today, UTC)",
    )
    p.add_argument("--data", type=Path, default=Path("data"))


def _select(a):
    events = [
        e
        for e in load_events(include_scheduled=a.include_scheduled)
        if (a.start is None or e.release_date >= a.start)
        and (a.end is None or e.release_date <= a.end)
    ]
    instants = build_instants(events, tuple(a.weeks), a.as_of)
    return events, instants


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="stopwatch", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("plan", help="list what would be downloaded (add --sizes for GB)")
    _common(p)
    p.add_argument("--sizes", action="store_true", help="ask the server for file sizes (HEAD)")

    p = sub.add_parser("collect", help="download day files, cut windows, drop the big zips")
    _common(p)
    p.add_argument("--keep-raw", action="store_true")

    p = sub.add_parser("analyze", help="compute reaction curves + figures")
    _common(p)
    p.add_argument("--results", type=Path, default=Path("results"))

    p = sub.add_parser("paper", help="assemble the mini paper from results.json")
    p.add_argument("--results", type=Path, default=Path("results"))
    p.add_argument("--out", type=Path, default=Path("paper/paper.md"))
    p.add_argument("--author", default="", help="name to print under the title (optional)")

    p = sub.add_parser("verify-events", help="re-check release dates against the BLS pages")
    p.add_argument("--include-scheduled", action="store_true")

    p = sub.add_parser("record", help="optional: record the live aggTrade stream")
    p.add_argument("--symbols", nargs="+", required=True)
    p.add_argument("--out", type=Path, default=Path("data/live"))
    p.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    p.add_argument("--max-seconds", type=float)

    p = sub.add_parser("verify-live", help="compare a live recording with the official archive")
    p.add_argument("--symbol", required=True)
    p.add_argument("--day", type=_d, required=True)
    p.add_argument("--data", type=Path, default=Path("data"))

    a = ap.parse_args(argv)

    if a.cmd == "plan":
        events, instants = _select(a)
        days = plan_days(instants)
        print(
            f"{len(events)} releases, {len(instants)} instants (releases + twins), "
            f"{len(days)} daily files for {a.symbol.upper()}"
        )
        if a.sizes:
            total = 0
            with requests.Session() as s:
                for d in days:
                    n = head_size(daily_path(a.symbol, d), session=s)
                    total += n or 0
                    print(f"  {d}  {'missing' if n is None else f'{n / 1e6:,.1f} MB'}")
            print(
                f"total download: {total / 1e9:,.2f} GB (raw zips are deleted after cutting windows)"
            )
    elif a.cmd == "collect":
        events, instants = _select(a)
        stats = collect(a.symbol, instants, a.data / "raw", a.data / "windows", keep_raw=a.keep_raw)
        print(json.dumps(stats))
    elif a.cmd == "analyze":
        events, instants = _select(a)
        res = run_analysis(a.data / "windows", a.symbol, events, instants)
        print(f"wrote {write_report(res, a.results)}")
    elif a.cmd == "paper":
        res = json.loads((a.results / "results.json").read_text())
        print(f"wrote {write_paper(res, a.out, a.author)}")
    elif a.cmd == "verify-events":
        bad = 0
        with requests.Session() as s:
            for e in load_events(include_scheduled=a.include_scheduled):
                ok, note = verify_event_source(e, s)
                bad += ok is False
                print(
                    f"{'OK ' if ok else ('BAD' if ok is False else '?? ')} {e.series} "
                    f"{e.release_date} {note}"
                )
        return 1 if bad else 0
    elif a.cmd == "record":
        summary = asyncio.run(
            record(
                [s.lower() for s in a.symbols],
                a.out,
                endpoint=a.endpoint,
                max_seconds=a.max_seconds,
            )
        )
        print(json.dumps(summary, indent=2))
    elif a.cmd == "verify-live":
        live = load_live(a.data / "live", a.symbol)
        print(json.dumps(compare_live_to_archive(live, a.data / "raw", a.symbol, a.day), indent=2))
    return 0
