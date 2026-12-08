## 1. The question

Some numbers move markets on a schedule. Twice a month, give or take, the US Bureau of Labor
Statistics (BLS) publishes the Consumer Price Index (CPI, the headline inflation number) or the
Employment Situation (the jobs report), at 8:30 a.m. US Eastern time [2]. Everyone who trades
for a living knows the clock is ticking, and the fastest traders are machines.

So here is a simple question: **after the clock hits 8:30:00, how many milliseconds go by before
the market visibly changes?**

Why it matters: this is the heart of the speed race in high-frequency trading. Before the
number is public, nobody can act on it. The moment it is public, the first trades that react
earn the best prices. How fast the crowd wakes up tells us how much of the market is built
for speed.

Why Bitcoin: it trades around the clock, so there is no opening bell to confuse the picture,
and a large public exchange archive records every trade with microsecond timestamps [3].
An old and well-known study did the same kind of exercise for currency markets, showing that
announcement surprises move exchange rates [1]. We do a simple, fully reproducible version with
free public data.

**What this paper is not:** it is not a trading strategy, it does not say which traders react,
and it makes no claim about cause and effect. It measures *when trading activity and price
movement become visibly different from normal*.
