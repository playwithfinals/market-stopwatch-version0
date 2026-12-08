# Sources: the receipts

Rule: a fact only goes into this project if it has a row here. Forums, blogs and memory are
leads, never sources. "Copy date" = when the page was read for this project (December 2026).

| # | Fact used | Official source |
|---|---|---|
| 1 | Daily SPOT aggTrades file path: `data/spot/daily/aggTrades/<SYMBOL>/<SYMBOL>-aggTrades-<YYYY-MM-DD>.zip`, plus a `.CHECKSUM` file | binance-public-data, `python/utility.py` and `python/download-aggTrade.py`: https://github.com/binance/binance-public-data |
| 2 | Column order of SPOT aggTrades; timestamps are microseconds from 2025-01-01 (milliseconds before); checksum files are sha256 | binance-public-data README: https://raw.githubusercontent.com/binance/binance-public-data/master/README.md |
| 3 | Dataset licence CC BY-NC-SA 4.0 (s.3.1); permitted non-commercial uses include academic research (s.4.1); no live proprietary trading (s.4.2); derivative work must credit Binance Vision and keep the same licence (s.4.5); no implied endorsement (s.8.2); respect rate limits (s.7.1) | Dataset terms, last updated 2026-08-26: https://raw.githubusercontent.com/binance/binance-public-data/master/TERMS_AND_CONDITIONS.md |
| 4 | Spot aggregate trades merge fills from the same taker order at the same price | Binance Spot API docs, market data endpoints: https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints |
| 5 | WebSocket facts used by the optional recorder: `aggTrade` payload fields, `m` = "is the buyer the market maker?", combined stream path, 24 h connection limit, `serverShutdown`, market-data-only endpoint `data-stream.binance.vision` | Spot WebSocket Streams doc: https://raw.githubusercontent.com/binance/binance-spot-api-docs/master/web-socket-streams.md |
| 6 | Actual CPI release dates 2025-2026 (the dates in each archive file name; October 2025 not published) | BLS CPI archive: https://www.bls.gov/bls/news-release/cpi.htm (copy 2026-12-04) |
| 7 | Actual Employment Situation release dates 2025-2026 (October 2025 not published; September 2025 data on 2025-11-20) | BLS archive: https://www.bls.gov/bls/news-release/empsit.htm (copy 2026-12-04) |
| 8 | Releases are at 08:30 ET; the 2025 lapse in appropriations moved or cancelled releases | BLS calendar pages, e.g. https://www.bls.gov/schedule/news_release/empSit.htm ; revised dates: https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm ; CPI embargo line "8:30 a.m. (ET)" in https://www.bls.gov/news.release/archives/cpi_05122026.htm |
| 9 | Scheduled but not yet confirmed: CPI (Nov 2026 data) on 2026-12-10 at 08:30 ET; Employment Situation (Nov 2026 data) on 2026-12-04 at 08:30 ET | https://www.bls.gov/news.release/archives/cpi_11102026.htm ; https://www.bls.gov/schedule/news_release/empSit.htm |
| 10 | Announcement surprises move exchange rates (lineage of the study design) | Andersen, Bollerslev, Diebold, Vega (2003), *American Economic Review* 93(1), 38-62; NBER w8959: https://www.nber.org/papers/w8959 |
| 11 | Dependency versions (resolved from PyPI on 2026-12-03 UTC): numpy 2.5.5, pandas 3.1.2, pyarrow 26.0.1, requests 2.34.2, websockets 17.4, matplotlib 3.11.2, tzdata 2026.6, pytest 9.2.0, ruff 0.17.6; Python 3.12.3 | PyPI; full list in `requirements.lock` |

## Test fixtures

Copied verbatim from official docs (see `tests/conftest.py`): the SPOT aggTrades example row
(source 2) and the WebSocket `aggTrade` payload (source 5). Everything else in `tests/` is
labeled TOY data that exists only to check code logic. No research result ever comes from
`tests/`.

## Not yet verified (kept honest)

- The two "scheduled" releases (#9) are excluded by default until confirmed. `python -m stopwatch
  verify-events --include-scheduled` re-checks every date against the BLS pages from your machine.
- Time 08:30 ET was read directly from release text/calendars for a sample of releases; the
  `verify-events` command checks all of them.
- Nothing has been downloaded from data.binance.vision yet by this project's author tooling: the
  build environment could not reach that host. See README "Status".
