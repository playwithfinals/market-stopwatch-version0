# Market Stopwatch ⏱️

**How many milliseconds does Bitcoin take to react to US inflation and jobs news?**

Twice a month the US government publishes a number everyone trades on (inflation, or the jobs
report) at exactly 8:30 a.m. New York time. This project lines up every trade around those
instants, compares them with ordinary days, and reads the stopwatch: *when does the market
visibly wake up?* It ends with a mini paper that writes itself from the results.

No result is typed by hand. This repo ships **without results on purpose**: you run it, the code
writes the numbers.

## The idea in one picture

```
BLS archives (official release dates)        Binance Vision archive (official trades)
   08:30 New York time -> UTC                   daily trade files + sha256 checksums
              |                                              |
              v                                              v
      release instants  +  "twin days" (same weekday, one week before/after, same clock time)
                               |  cut +-120 s windows, delete the big files
                               v
         count trades / volume / price move in [T, T+h)     h = 1 ms ... 60 s
                               v
         R(h) = activity after releases / activity on twin days      (R = 1: nothing special)
                               v
          "wakes up at ___ ms"  + before-release sanity check  ->  results + mini paper
```

Why twin days? Crypto gets busier through the US morning anyway. Comparing 8:30 on a release day
with 8:30 on the same weekday a week earlier and later removes that daily rhythm.

## Run it

```bash
pip install -e ".[dev]"
python -m stopwatch plan    --symbol BTCUSDT --sizes   # what will be downloaded, in GB. Look first.
python -m stopwatch collect --symbol BTCUSDT           # checksum-verified; keeps only small windows
python -m stopwatch analyze --symbol BTCUSDT           # curves + figures in results/
python -m stopwatch paper   --author "Your Name"       # builds paper/paper.md from results.json
```

Start small if you like: add `--start 2026-06-01 --end 2026-11-10` to any command.
Twin days are one week either side by default; `--weeks -2 -1 1 2` gives four (more files).

## What you get

| file | what |
|---|---|
| `results/fig_stopwatch.png` | the hero chart: trades, volume, price move vs time after release, with the detected "wakes up" line |
| `results/fig_before_release_check.png` | the same curves *before* the release. They should hug 1. If not, the method is not trustworthy |
| `results/fig_by_series.png` | inflation vs jobs: which wakes the market faster |
| `results/results.json`, `results.md` | every number |
| `paper/paper.md` | abstract, method, results, limits, references, generated from the numbers |

## Be honest with yourself: what this is and is not

- It measures **when trading activity and price movement become visibly different from normal**.
- It does **not** say who reacted, and it proves nothing about cause and effect.
- It measures from the *scheduled* 8:30:00. The true instant the number reaches traders is unobserved.
- It sees executed trades, not the order book.
- A "trade" is an aggregated-trade record: Binance merges fills from one taker order at the same price.
- About 44 releases is a small sample, so bands are wide at the shortest horizons. That is the real
  resolution limit and the paper says so.
- Not a trading strategy. No profit claims.

## Status: what is verified and what is not

| | Status |
|---|---|
| 33 automated tests pass (readers, ET->UTC with daylight saving, twin days, window cutting, curve math, detection rule, checksum download via a local test server, recorder via a local test server, full analyze->paper pipeline) | verified in the build environment |
| Test fixtures: official README row and official WebSocket payload copied verbatim; everything else is labeled TOY and only checks code logic | verified |
| Release dates: 44 actual releases transcribed from the official BLS archive lists, each with its source link; a test checks each link's date equals the table date | verified against the pages read; `verify-events` re-checks all from your machine |
| Download from data.binance.vision, real run, real results | **not done**: the build environment cannot reach that host. You run it. |
| Live recorder against the real Binance endpoint | **not done**: tested only against a local server. Try `python -m stopwatch record --symbols btcusdt --max-seconds 20` first. |
| Two scheduled releases (2026-12-04 jobs, 2026-12-10 CPI) | in the table as `scheduled`, **excluded** until confirmed (`--include-scheduled` to use them) |

## Choices register

Everything that is *our* decision rather than an official fact lives in `src/stopwatch/config.py`:

| choice | value | why / how to stress it |
|---|---|---|
| horizons | 1, 2, 5, 10, 20, 50, 100, 200, 500 ms, 1, 2, 5, 10, 30, 60 s | log-spaced from the first millisecond to the first minute |
| twin days | same weekday, -1 and +1 week | add `--weeks -2 -1 1 2` to test |
| window kept | +-120 s per instant | analysis uses at most 60 s |
| detection | band's lower end above 1 for 3 horizons in a row | guards against one-off flukes |
| bootstrap | 2000 resamples of releases, seed 0 | |
| download pause | 0.5 s | the terms ask users to respect rate limits; no numeric limit was found |

## Checks built in

- Every download is verified against Binance's own sha256 file; a mismatch deletes the file.
- Timestamp unit (milliseconds vs microseconds) is detected, and every timestamp must lie inside
  the file's UTC day or the run stops.
- A before-release curve is always produced as a falsification check.
- Release days that coincide with a twin day are skipped.
- `verify-events` compares each release date and 8:30 a.m. (ET) with the official page.

## Optional: catch a release live

The next scheduled CPI is 2026-12-10 at 8:30 a.m. ET (13:30 UTC), per the BLS. `record` writes the
live trade stream to gzip files and counts missing IDs; once Binance publishes that day's archive,
`verify-live` compares your recording with it, trade by trade.

## Data terms

Trade data: Binance Vision, CC BY-NC-SA 4.0, non-commercial use. Derived figures, tables and the
paper are shared under the same licence with attribution to Binance Vision. Raw files are not
included. Binance has not endorsed this project. Code: MIT. This is not legal advice; read
`TERMS_AND_CONDITIONS.md` in the Binance repo.

## Layout

```
src/stopwatch/
  events.py    release calendar -> UTC instants, twin days, date verifier
  fetch.py     checksum-verified downloads + manifest
  readers.py   official file parser (hard-fails on surprises)
  windows.py   cut small windows, drop the big files
  curves.py    the science: R(h), bootstrap band, detection
  report.py    figures and results.md
  paper.py     mini paper from results.json   (text lives in sections/)
  record.py, verify.py   optional live recorder and its receipts
SOURCES.md     every fact -> official link
```
