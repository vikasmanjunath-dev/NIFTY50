# Accuracy candidates on the 500 track: rule written before any run (T-138 to T-143, KR7.2, KR7.3, R-16)

Written 2026-12-17 and committed before `scripts/run_vol_500.py` is first run. Not changed after.

**Base.** Variant B of `docs/UNSEEN_RULE.md` (frozen model plus announced dates), 5-day horizon, scored on the same non-Nifty-50 stocks.
**Windows.** Dev 2022-01-03 to 2024-06-28 (fit on rows whose outcome ended by 2021-12-24). Confirm 2024-07-01 to 2025-12-15 (refit with outcomes to 2024-06-21).
The last 12 months (from 2025-12-16) stay unopened. Each candidate is fitted the same way as the base, so only the change differs.

**Candidates (six, no others before the holdout).**
1. Pooled: also train on the unseen stocks' own earlier rows (liquid universe, 2020 on), with segment as an input.
2. Range: Parkinson and Rogers-Satchell volatility (5, 22 days) and up/down semivariance (22 days) added.
3. Market and sector: sector mean of 5- and 22-day volatility per day, and the stock's 66-day correlation with the Nifty 50 average return.
4. Microstructure: trades per share, close versus VWAP, delivery share (5-day mean), Amihud illiquidity (22-day).
5. Conformal ranges (KR7.3): 90% 5-day move range from the median forecast, widened or narrowed per segment by an adaptive rule (step 0.02), calibrated on past misses only. Pass: coverage 88 to 92% in each segment, dev and confirm.
6. QLIKE level: the volatility-level model trained on QLIKE loss instead of squared error. Reported as QLIKE beside AUC.

**Adoption (1 to 4).** AUC gain over base pooled across the three segments: 95% date-block interval (20 days, 500 reps) above zero in dev AND in confirm,
Holm-corrected over the four on confirm. Adopted candidates are then combined once; the combination is adopted only if it clears the same test against the base.
**Adoption (6).** Mean QLIKE lower than base in dev and confirm with the interval of the difference below zero.
Anything not adopted is recorded as rejected in `docs/AUC_PLAN.md` with its numbers.
