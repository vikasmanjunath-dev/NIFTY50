# Candlestick definitions (T-183, IF-09). Fixed before any pattern study (`docs/INTRADAY_RULE.md`); code: `nifty_analyser/features/intraday_patterns.py`

Notation per bar: o h l c; body = |c−o|; range = h−l; upper = h−max(o,c); lower = min(o,c)−l. Bar 1 and bar 2 are the previous and second-previous bars of the **same session**.
**ATR** = mean high−low of the 20 bars before the bar, same stock, across days; fewer than 20 → no flag. Flags use completed bars only and read nothing after the bar.
"Big" = body ≥ 0.5 ATR. A flag is shape only: no direction, no signal (D-013).

| Pattern | Rule |
|---|---|
| doji | body ≤ 0.1 range, range ≥ 0.3 ATR |
| dragonfly_doji | doji shape, lower ≥ 0.6 range, upper ≤ 0.1 range |
| hammer | body > 0.1 range, lower ≥ 2 body, upper ≤ 0.1 range, range ≥ 0.5 ATR |
| shooting_star | mirror of hammer (upper ≥ 2 body, lower ≤ 0.1 range) |
| bull_marubozu / bear_marubozu | body ≥ 0.9 range, range ≥ 0.8 ATR, up / down bar |
| bull_engulfing | bar 1 down, bar up, o ≤ c₁, c ≥ o₁, body > body₁, body big |
| bear_engulfing | mirror |
| bull_harami | bar 1 down and big, bar up, body inside bar 1's body (o ≥ c₁, c ≤ o₁), smaller |
| bear_harami | mirror |
| piercing | bar 1 down and big, bar up, o ≤ c₁, closes above bar 1's body midpoint and below o₁ |
| dark_cloud | mirror |
| morning_star | bar 2 down and big; bar 1 body ≤ 0.3 × bar 2 body and its top below c₂; bar up closing above bar 2's body midpoint |
| evening_star | mirror |
| three_soldiers | three up bars, rising closes, each open inside the previous body, each body big, upper ≤ 0.3 body |
| three_crows | mirror |
| inside_bar | h ≤ h₁, l ≥ l₁, at least one strict |
| outside_bar | h > h₁ and l < l₁ |
| nr4 / nr7 | range below each of the previous 3 / 6 ranges (same session) |

20 patterns. Dropped from the plan's list: gravestone doji (covered by shooting_star). Each has a positive and a negative hand-built fixture in `tests/test_intraday_patterns.py`; a truncation test proves no look-ahead.
