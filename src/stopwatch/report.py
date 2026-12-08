"""Figures and a short results.md. Every number is read from results.json, never typed."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

LABELS = {"trades": "number of trades", "volume": "traded volume (BTC)", "move": "price move (bps)"}
SERIES_NAMES = {"CPI": "Inflation (CPI)", "EmploymentSituation": "Jobs report"}


def fmt_ms(ms: float | None) -> str:
    if ms is None:
        return "not detected"
    return f"{ms:g} ms" if ms < 1000 else f"{ms / 1000:g} s"


def _arr(xs):
    return np.array([np.nan if x is None else x for x in xs], dtype=float)


def _axis_ticks(ax, hz):
    ticks = [t for t in (1, 10, 100, 1_000, 10_000, 60_000) if hz[0] <= t <= hz[-1]]
    ax.set_xscale("log")
    ax.set_xticks(ticks)
    ax.set_xticklabels([fmt_ms(t) for t in ticks])
    ax.minorticks_off()


def plot_stopwatch(res: dict, out: Path, scope: str = "all", part: str = "post") -> Path:
    hz = np.array(res["horizons_ms"])
    cur = res["curves"][scope][part]
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8))
    for ax, met in zip(axes, ("trades", "volume", "move")):
        c = cur[met]
        R, lo, hi = _arr(c["R"]), _arr(c["lo"]), _arr(c["hi"])
        ax.fill_between(hz, lo, hi, alpha=0.25, label="95% band")
        ax.plot(hz, R, marker="o", ms=3, label="release vs twin days")
        ax.axhline(1.0, color="gray", lw=1, ls="--")
        ax.set_yscale("log")
        _axis_ticks(ax, hz)
        ax.set_title(LABELS[met])
        ax.set_xlabel("time after release" if part == "post" else "time before release")
        if part == "post":
            d = c.get("detect_ms")
            if d is not None:
                ax.axvline(d, color="crimson", lw=1.5)
                ax.text(
                    d,
                    ax.get_ylim()[1],
                    f" wakes up\n at {fmt_ms(d)}",
                    color="crimson",
                    va="top",
                    fontsize=8,
                )
    axes[0].set_ylabel("times normal  (1 = nothing special)")
    axes[0].legend(fontsize=7, loc="lower right")
    title = (
        "Market Stopwatch: reaction after the release"
        if part == "post"
        else "Sanity check: the same curves BEFORE the release (should hug 1)"
    )
    fig.suptitle(
        f"{title}  [{res['meta']['symbol']}, {cur['trades']['n_events']} releases, "
        f"{SERIES_NAMES.get(scope, 'all releases')}]",
        fontsize=10,
    )
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


def plot_by_series(res: dict, out: Path) -> Path:
    hz = np.array(res["horizons_ms"])
    fig, ax = plt.subplots(figsize=(6.5, 4))
    for scope, cdata in res["curves"].items():
        if scope == "all":
            continue
        c = cdata["post"]["trades"]
        ax.plot(
            hz,
            _arr(c["R"]),
            marker="o",
            ms=3,
            label=f"{SERIES_NAMES.get(scope, scope)} (n={cdata['n_events']})",
        )
        ax.fill_between(hz, _arr(c["lo"]), _arr(c["hi"]), alpha=0.15)
    ax.axhline(1.0, color="gray", lw=1, ls="--")
    ax.set_yscale("log")
    _axis_ticks(ax, hz)
    ax.set_xlabel("time after release")
    ax.set_ylabel("trades, times normal")
    ax.legend(fontsize=8)
    ax.set_title("Which news wakes the market faster?")
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


def write_report(res: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps(res, indent=2))
    plot_stopwatch(res, out_dir / "fig_stopwatch.png", "all", "post")
    plot_stopwatch(res, out_dir / "fig_before_release_check.png", "all", "pre")
    if len([s for s in res["curves"] if s != "all"]) > 1:
        plot_by_series(res, out_dir / "fig_by_series.png")

    m = res["meta"]
    lines = [
        "# Market Stopwatch results",
        "",
        (
            f"Symbol `{m['symbol']}`; {m['events_used']} of {m['events_requested']} releases usable "
            f"({m['first_release']} to {m['last_release']}); median twin days per release: "
            f"{m['median_twins_per_event']}."
        ),
        "",
        "All numbers are produced by code from `results.json`.",
        "",
        "| scope | releases | metric | first detected reaction | before-release false-alarm share |",
        "|---|---|---|---|---|",
    ]
    for scope, c in res["curves"].items():
        for met in ("trades", "volume", "move"):
            fa = c["pre"][met]["false_alarm_share"]
            lines.append(
                f"| {SERIES_NAMES.get(scope, scope)} | {c['n_events']} | {LABELS[met]} | "
                f"{fmt_ms(c['post'][met]['detect_ms'])} | "
                f"{'n/a' if fa is None else f'{fa:.0%}'} |"
            )
    lines += [
        "",
        "![stopwatch](fig_stopwatch.png)",
        "",
        "![before-release check](fig_before_release_check.png)",
    ]
    path = out_dir / "results.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
