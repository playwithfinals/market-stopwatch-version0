## 2. Data

**Release times (the clock).** The release dates come from the BLS archives of CPI and
Employment Situation news releases [2]. We use the dates the releases were *actually* issued,
not the original schedule: the 2025 lapse in US government appropriations meant the October
2025 CPI and Employment Situation releases were not published at all, and some others were
moved [2]. Every release in our table carries the link to its official archive page
(`src/stopwatch/data/bls_events.csv`). Clock time is 8:30 a.m. US Eastern, converted to UTC with
the time-zone database so that daylight saving time is handled correctly.

**Trades (the market).** Binance's public archive provides daily files of aggregated trades
for each spot symbol, with a checksum file for every download [3]. Timestamps are in
microseconds from 1 January 2025 onward [3]. An aggregated trade merges the fills of one taker
order that happen at the same price [4], so "a trade" below means one aggregated-trade record. We
use only the matching-engine timestamp stored in the file.

**Rules of use.** The archive is licensed CC BY-NC-SA 4.0 and its terms limit use to
non-commercial purposes such as academic research; shared derivative work must credit Binance
Vision and carry the same license [3]. This project is non-commercial research, the raw files are
not redistributed, and the figures and tables derived from them are shared under CC BY-NC-SA 4.0.
Contains data from Binance Vision (data.binance.vision). Binance has not endorsed this project.
