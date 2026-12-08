## 5. Limits (read these before quoting anything)

- **Few events.** A few dozen releases is enough for a clear picture of big reactions but gives
  wide bands at the shortest horizons, where only a handful of trades happen per millisecond.
- **Nominal clock.** We measure from the scheduled 8:30:00. The true instant the number reaches
  traders may differ slightly, and we cannot observe it.
- **Trades only.** We see executed trades, not the order book or quotes, which can react
  earlier. We also cannot see *who* trades.
- **Aggregated trades.** A "trade" is an aggregated-trade record, not an order or a single
  fill [4].
- **Other news.** Twin days can contain other 8:30 a.m. data releases that are not in our table,
  and releases can coincide with other events. We do not model this.
- **Size of the surprise.** We do not use market forecasts, so we cannot separate good from
  bad surprises or big from small ones.
- **One venue, one asset class.** Results describe one spot symbol on one exchange.
- **Association, not cause.** Nothing here proves why anyone traded.
- **Not advice.** This is not a trading strategy and makes no profit claim.
