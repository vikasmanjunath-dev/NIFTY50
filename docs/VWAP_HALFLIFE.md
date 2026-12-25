# How long does a gap to VWAP last? (T-176, KR8.4, descriptive)

Data: Yahoo 5-minute bars, 499 names, 61 sessions to 2026-12-18 (`reports/vwap_halflife.json`, `scripts/study/run_vwap_halflife.py`). Under `docs/INTRADAY_RULE.md`
this store is too short for any adoption claim: these are descriptions with n and intervals, not trading rules, and nothing here is a signal.

**Measure.** x = (close − session VWAP) / VWAP at each 5-minute bar. Fit x[t] = a + φ·x[t−1] within sessions, pooled over names in a segment and
time bucket; half-life = −ln 2 / ln φ, in 5-minute bars. 95% interval: 200 resamples of whole sessions, seed 0.

| Bucket | Large | Mid | Small |
|---|---|---|---|
| 09:15–10:00 | 3.6 [3.2, 4.2] | 3.7 [3.2, 4.4] | 3.5 [3.2, 4.0] |
| 10:00–11:30 | 13.3 [12.0, 14.7] | 12.5 [11.7, 13.2] | 11.4 [10.8, 12.2] |
| 11:30–13:30 | 31.8 [27.5, 37.6] | 29.8 [26.1, 33.5] | 26.3 [24.0, 29.0] |
| 13:30–15:00 | 31.1 [24.7, 38.1] | 29.8 [26.1, 33.0] | 27.1 [23.5, 29.7] |
| 15:00–15:30 | 17.8 [13.6, 24.6] | 14.7 [12.3, 17.3] | 15.2 [13.4, 17.0] |

**Reading it, honestly.**
- A gap to VWAP lasts about 3 to 4 bars (under 20 minutes) in the first 45 minutes, 11 to 13 bars (about an hour) before 11:30, and more than 25 bars (over two hours) at midday and early afternoon.
- This is mostly arithmetic, not behaviour: VWAP is a running average of the day, so late in the day it barely moves and a gap persists. The
  half-life measures how long the gap lasts, not whether price comes back to VWAP. Nothing here says price reverts to VWAP, and no entry or exit was tested.
- Segments differ little; small caps revert a little faster than large ones from 10:00 on (intervals partly overlap midday).
- The first bar's volume is mostly missing in the feed (B-80), so VWAP in the first 15 minutes is slightly off the exchange's; that bucket is the least reliable.
- 61 sessions is one market regime. Re-run when the store has a year (the toolkit and script are ready).
