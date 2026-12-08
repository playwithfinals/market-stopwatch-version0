## 3. Method

The idea in one sentence: compare the seconds after a release with the *same clock time on
ordinary days*, and see when the difference becomes too big to be luck.

Each step is small and labeled.

1. **Release instant `T`.** Take the official release date and 8:30 a.m. Eastern. Convert to
   UTC.
2. **Twin days.** For every release, build "twins": the same weekday and the same clock time,
   one week before and one week after. Skip a twin if it is itself a release day. Twins
   share the weekday and the time-of-day pattern, so the usual morning ramp-up is in both.
3. **Count the activity.** For an instant `T` and a horizon `h` (from 1 millisecond up to 60
   seconds) count what happens in the window from `T` up to `T + h`: the number of trades, the
   total volume, and the size of the price move since the last trade before `T`. The price
   move is `|ln(P(T+h) / P(T-))|` in basis points (1 basis point = 0.01%).
4. **Compare with the twins.** For horizon `h`, add up the activity after all releases, add up
   the average activity of their twins, and divide:

   `R(h) = (sum over releases of activity after the release) / (sum over releases of the twins' average activity)`

   `R = 1` means "nothing special". `R = 2` means "twice as busy as normal".
5. **How sure are we?** Draw releases with replacement from our list, recompute `R(h)`, and
   repeat that many times (the exact count is in the choices register). The middle 95% of those
   results is the *band*. A wide band means "we cannot tell yet".
6. **Detect the reaction.** The reaction is "detected" at the first horizon where the lower end
   of the band stays above 1 for several horizons in a row. This is the stopwatch reading.
7. **Check the method on the past.** Do the same calculation for windows *before* `T`
   (from `T - h` up to `T`). A trustworthy method should hug 1 there. We report the share of
   horizons where it does not.

Every design choice (horizons, twin offsets, repeat counts) lives in one file and is listed in
the README's choices register.
