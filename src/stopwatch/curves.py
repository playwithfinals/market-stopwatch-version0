"""The science: how much more trading happens after a release than on 'twin' days?

For an instant T (a release, or a twin of it) and a horizon h we count what happens in the
window [T, T+h):  number of trades, traded volume, and the absolute price move since the last
trade before T. We do the same BEFORE the instant ([T-h, T)) as a falsification check.

Then, over all releases:   R(h) = sum over releases of (activity after the release)
                                   / sum over releases of (average activity on its twin days)
R = 1 means "nothing special". A reaction is DETECTED at the first horizon where the 95%
bootstrap band (resampling releases) stays above 1 for several horizons in a row.
"""

from __future__ import annotations

import warnings
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from .config import CHOICES, Choices
from .events import Event, Instant
from .windows import window_path

METRICS = ("trades", "volume", "move")


def load_window(windows_dir: Path, symbol: str, instant_id: str) -> pd.DataFrame | None:
    p = window_path(windows_dir, symbol, instant_id)
    if not p.exists():
        return None
    return pd.read_parquet(p)


def instant_metrics(df: pd.DataFrame, T: pd.Timestamp, horizons_ms) -> dict[str, np.ndarray]:
    """Activity after [T, T+h) and before [T-h, T) for every horizon h (milliseconds)."""
    n = len(horizons_ms)
    if df is None or df.empty:
        nan = np.full(n, np.nan)
        return {
            k: nan.copy()
            for k in ("trades", "volume", "move", "trades_pre", "volume_pre", "move_pre")
        }
    df = df.sort_values(["ts", "agg_id"], kind="stable")
    t = pd.DatetimeIndex(df["ts"]).asi8
    p = df["price"].to_numpy("float64")
    q = df["qty"].to_numpy("float64")
    cs = np.concatenate([[0.0], np.cumsum(q)])
    h = np.asarray(horizons_ms, dtype="int64") * 1_000_000
    T_ns = int(pd.Timestamp(T).value)

    i_T = int(np.searchsorted(t, T_ns, side="left"))  # first trade at/after T
    i_after = np.searchsorted(t, T_ns + h, side="left")  # first trade at/after T+h
    i_before = np.searchsorted(t, T_ns - h, side="left")  # first trade at/after T-h

    out = {
        "trades": (i_after - i_T).astype("float64"),
        "volume": cs[i_after] - cs[i_T],
        "trades_pre": (i_T - i_before).astype("float64"),
        "volume_pre": cs[i_T] - cs[i_before],
    }
    nan = np.full(n, np.nan)
    if i_T == 0:
        out["move"], out["move_pre"] = nan, nan.copy()
    else:
        p0 = p[i_T - 1]  # last trade strictly before T
        out["move"] = np.abs(np.log(p[i_after - 1] / p0)) * 1e4  # basis points
        mp = nan.copy()
        ok = i_before > 0
        mp[ok] = np.abs(np.log(p0 / p[i_before[ok] - 1])) * 1e4
        out["move_pre"] = mp
    return out


def ratio_curve(E: np.ndarray, P: np.ndarray, n_boot: int, seed: int) -> dict:
    """R(h) = sum(E)/sum(P) per horizon with a 95% bootstrap band over releases (rows)."""
    ok = np.isfinite(E).all(axis=1) & np.isfinite(P).all(axis=1)
    E, P = E[ok], P[ok]
    n, k = E.shape
    if n == 0:
        nan = [None] * k
        return {"n_events": 0, "R": nan, "lo": nan, "hi": nan}
    rng = np.random.default_rng(seed)
    with np.errstate(divide="ignore", invalid="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        R = E.sum(0) / P.sum(0)
        idx = rng.integers(0, n, size=(n_boot, n))
        Rb = E[idx].sum(1) / P[idx].sum(1)
        Rb = np.where(np.isfinite(Rb), Rb, np.nan)
        lo, hi = np.nanpercentile(Rb, [2.5, 97.5], axis=0)

    def clean(a):
        return [None if not np.isfinite(x) else float(x) for x in a]

    return {"n_events": int(n), "R": clean(R), "lo": clean(lo), "hi": clean(hi)}


def detect(lo: list, horizons_ms, persistence: int) -> int | None:
    """First horizon where the lower band stays above 1 for `persistence` horizons in a row."""
    above = np.array([x is not None and x > 1.0 for x in lo])
    for j in range(len(above) - persistence + 1):
        if above[j : j + persistence].all():
            return int(horizons_ms[j])
    return None


def _nearest_idx(horizons_ms, target_ms: int) -> int:
    return int(np.argmin(np.abs(np.asarray(horizons_ms) - target_ms)))


def run_analysis(
    windows_dir: Path,
    symbol: str,
    events: list[Event],
    instants: list[Instant],
    ch: Choices = CHOICES,
) -> dict:
    hz = list(ch.horizons_ms)
    by_event: dict[int, dict[str, list[Instant]]] = {}
    for i in instants:
        by_event.setdefault(i.event_index, {"event": [], "placebo": []})[i.kind].append(i)

    keys = ("trades", "volume", "move", "trades_pre", "volume_pre", "move_pre")
    rows: dict[str, list] = {f"E_{k}": [] for k in keys} | {f"P_{k}": [] for k in keys}
    kept: list[int] = []
    n_twins: list[int] = []
    for ei in sorted(by_event):
        grp = by_event[ei]
        if len(grp["event"]) != 1:
            continue
        ev = grp["event"][0]
        m_e = instant_metrics(load_window(windows_dir, symbol, ev.id), ev.ts, hz)
        if not np.isfinite(m_e["trades"]).all():
            continue
        twins = []
        for pl in grp["placebo"]:
            m = instant_metrics(load_window(windows_dir, symbol, pl.id), pl.ts, hz)
            if np.isfinite(m["trades"]).all():
                twins.append(m)
        if not twins:
            continue
        kept.append(ei)
        n_twins.append(len(twins))
        for k in keys:
            rows[f"E_{k}"].append(m_e[k])
            with warnings.catch_warnings():  # a column can be all-NaN (e.g. no earlier trade)
                warnings.simplefilter("ignore", RuntimeWarning)
                rows[f"P_{k}"].append(np.nanmean([m[k] for m in twins], axis=0))

    arr = {k: np.array(v) for k, v in rows.items()}
    series_of = np.array([events[i].series for i in kept])
    scopes = {"all": np.ones(len(kept), dtype=bool)}
    for s in sorted(set(series_of)):
        scopes[s] = series_of == s

    curves: dict = {}
    for name, mask in scopes.items():
        if not mask.any():
            continue
        post, pre = {}, {}
        for met in METRICS:
            c = ratio_curve(arr[f"E_{met}"][mask], arr[f"P_{met}"][mask], ch.n_boot, ch.seed)
            c["detect_ms"] = detect(c["lo"], hz, ch.persistence)
            post[met] = c
            cp = ratio_curve(
                arr[f"E_{met}_pre"][mask], arr[f"P_{met}_pre"][mask], ch.n_boot, ch.seed
            )
            flagged = [x is not None and x > 1.0 for x in cp["lo"]]
            cp["false_alarm_share"] = float(np.mean(flagged)) if flagged else None
            pre[met] = cp
        curves[name] = {"n_events": int(mask.sum()), "post": post, "pre": pre}

    j1, j60 = _nearest_idx(hz, 1_000), len(hz) - 1
    per_event = []
    for r, ei in enumerate(kept):
        e = events[ei]
        te, tp = arr["E_trades"][r, j1], arr["P_trades"][r, j1]
        per_event.append(
            {
                "series": e.series,
                "ref_period": e.ref_period,
                "date": e.release_date.isoformat(),
                "trades_event_1s": float(te),
                "trades_twin_1s": float(tp),
                "ratio_1s": float(te / tp) if tp > 0 else None,
                "move_event_1s_bps": float(arr["E_move"][r, j1]),
                "move_event_60s_bps": float(arr["E_move"][r, j60]),
            }
        )

    first = min((events[i].release_date for i in kept), default=None)
    last = max((events[i].release_date for i in kept), default=None)
    return {
        "meta": {
            "symbol": symbol.upper(),
            "events_requested": len(events),
            "events_used": len(kept),
            "median_twins_per_event": float(np.median(n_twins)) if n_twins else None,
            "first_release": first.isoformat() if first else None,
            "last_release": last.isoformat() if last else None,
            "choices": asdict(ch),
            "ref_horizon_1s_ms": hz[j1],
            "ref_horizon_long_ms": hz[j60],
        },
        "horizons_ms": hz,
        "curves": curves,
        "per_event": per_event,
    }
