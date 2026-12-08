"""Assemble the mini paper. Static sections hold no numbers; every number comes from results.json."""

from __future__ import annotations

from importlib import resources
from pathlib import Path

from .report import LABELS, SERIES_NAMES, fmt_ms


def _section(name: str) -> str:
    return resources.files("stopwatch").joinpath(f"sections/{name}.md").read_text("utf-8").strip()


def _abstract(res: dict) -> str:
    m, allc = res["meta"], res["curves"]["all"]
    tr, vo, mv = (allc["post"][k]["detect_ms"] for k in ("trades", "volume", "move"))
    head = (
        f"We measure how quickly {m['symbol']} trading reacts to scheduled US inflation (CPI) and "
        f"jobs (Employment Situation) releases, using {m['events_used']} releases between "
        f"{m['first_release']} and {m['last_release']} and public exchange data with "
        f"microsecond timestamps. Each release is compared with its twin days (same weekday and "
        f"clock time, one week before and after)."
    )
    if all(x is None for x in (tr, vo, mv)):
        body = (
            " No reaction is statistically distinguishable from the twin-day baseline at any of "
            f"the horizons we tested (up to {fmt_ms(m['ref_horizon_long_ms'])})."
        )
    else:
        parts = []
        for name, d in (
            ("the number of trades", tr),
            ("traded volume", vo),
            ("price movement", mv),
        ):
            parts.append(f"{name}: {fmt_ms(d)}")
        body = (
            " The first horizon at which activity is reliably above normal is, for "
            + "; ".join(parts)
            + "."
        )
    fa = allc["pre"]["trades"]["false_alarm_share"]
    tail = (
        ""
        if fa is None
        else f" As a sanity check, the same method applied to the time before the release flags "
        f"{fa:.0%} of horizons for trade counts."
    )
    return "## Abstract\n\n" + head + body + tail


def _results(res: dict) -> str:
    m = res["meta"]
    out = [
        "## 4. Results",
        "",
        (
            f"Releases used: {m['events_used']} of {m['events_requested']} requested "
            f"(median {m['median_twins_per_event']} twin days each)."
        ),
        "",
    ]
    out += [
        "| scope | releases | metric | first detected reaction | before-release false-alarm share |",
        "|---|---|---|---|---|",
    ]
    for scope, c in res["curves"].items():
        for met in ("trades", "volume", "move"):
            fa = c["pre"][met]["false_alarm_share"]
            out.append(
                f"| {SERIES_NAMES.get(scope, scope)} | {c['n_events']} | {LABELS[met]} | "
                f"{fmt_ms(c['post'][met]['detect_ms'])} | "
                f"{'n/a' if fa is None else f'{fa:.0%}'} |"
            )
    out += [
        "",
        "![Market Stopwatch](../results/fig_stopwatch.png)",
        "",
        (
            "*Figure 1. Activity after the release as a multiple of twin-day activity, with the "
            "95% band. The red line marks the first detected reaction.*"
        ),
        "",
    ]
    pe = [e for e in res["per_event"] if e["ratio_1s"] is not None]
    if pe:
        best = max(pe, key=lambda e: e["ratio_1s"])
        out += [
            (
                f"**A real example.** On {best['date']} ({SERIES_NAMES.get(best['series'], best['series'])}, "
                f"data for {best['ref_period']}), {best['trades_event_1s']:.0f} trades happened in the first "
                f"{fmt_ms(m['ref_horizon_1s_ms'])} after the release, against an average of "
                f"{best['trades_twin_1s']:.1f} at the same time on its twin days "
                f"({best['ratio_1s']:.1f} times normal). This is the largest ratio in the sample."
            ),
            "",
        ]
    out += [
        "![Before-release check](../results/fig_before_release_check.png)",
        "",
        (
            "*Figure 2. The same curves for the window before the release. A trustworthy method "
            "should stay near 1.*"
        ),
        "",
    ]
    if len([s for s in res["curves"] if s != "all"]) > 1:
        out += [
            "![By series](../results/fig_by_series.png)",
            "",
            "*Figure 3. Trade activity after the release, split by release type.*",
            "",
        ]
    return "\n".join(out)


def write_paper(res: dict, out: Path, author: str = "") -> Path:
    title = (
        "# How fast does Bitcoin react to US inflation and jobs news?\n\n"
        "*A millisecond stopwatch built from public data*"
    )
    byline = f"\n\n{author}" if author else ""
    parts = [
        title + byline,
        _abstract(res),
        _section("intro"),
        _section("data"),
        _section("method"),
        _results(res),
        _section("limitations"),
        _section("repro"),
        _section("references"),
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    return out
