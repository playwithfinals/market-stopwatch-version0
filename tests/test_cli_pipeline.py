import re
from datetime import date

import pandas as pd
from conftest import make_zip  # noqa: F401  (kept for symmetry with other tests)

from stopwatch.cli import main
from stopwatch.events import build_instants, load_events
from stopwatch.windows import window_path


def _toy_windows(data_dir, events, instants):
    """TOY: releases get 8 quick trades, twins 1. Test-only data to exercise the pipeline."""
    for i in instants:
        n_after = 8 if i.kind == "event" else 1
        off = [-30_000] + [k * 0.1 for k in range(n_after)]
        ts = [i.ts + pd.Timedelta(milliseconds=o) for o in off]
        df = pd.DataFrame(
            {
                "agg_id": range(len(ts)),
                "price": [100.0 + 0.01 * k for k in range(len(ts))],
                "qty": [1.0] * len(ts),
                "ts": pd.DatetimeIndex(ts).as_unit("ns"),
                "buyer_is_maker": False,
            }
        )
        p = window_path(data_dir / "windows", "BTCUSDT", i.id)
        p.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(p, index=False)


def test_plan_prints_counts(capsys):
    main(["plan", "--start", "2026-11-06", "--end", "2026-11-10", "--as-of", "2026-12-03"])
    out = capsys.readouterr().out
    assert "2 releases" in out and "daily files" in out


def test_analyze_then_paper_on_toy_windows(tmp_path):
    args = [
        "--start",
        "2026-08-01",
        "--end",
        "2026-11-10",
        "--as-of",
        "2026-12-03",
        "--data",
        str(tmp_path),
    ]
    evs = [e for e in load_events() if date(2026, 8, 1) <= e.release_date <= date(2026, 11, 10)]
    ins = build_instants(evs, (-1, 1), date(2026, 12, 3))
    _toy_windows(tmp_path, evs, ins)
    res_dir = tmp_path / "res"
    assert main(["analyze", *args, "--results", str(res_dir)]) == 0
    for f in (
        "results.json",
        "results.md",
        "fig_stopwatch.png",
        "fig_before_release_check.png",
        "fig_by_series.png",
    ):
        assert (res_dir / f).exists(), f
    paper = tmp_path / "paper.md"
    assert main(["paper", "--results", str(res_dir), "--out", str(paper)]) == 0
    text = paper.read_text()
    assert "## Abstract" in text and "## 6. Reproduce it" in text and "## References" in text
    assert not re.search(r"\bnan\b", text.lower()) and "{" not in text
    assert "A real example" in text
