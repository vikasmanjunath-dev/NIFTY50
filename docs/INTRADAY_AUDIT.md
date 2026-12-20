# Audit list: intraday backend built 2026-12-20 (spikes, journal, scanner, alerts, breadth, stocks in play, wording guard)

Status: list only, nothing started. Two defects below were confirmed by running code (marked **[confirmed]**); the rest are checks still to run.

| ID | P | Task | Pass check |
|---|---|---|---|
| IA-01 | P0 | **[confirmed]** Scanner `!=` matches missing values (a NaN row counted as `!= 5`), against the module's own rule that a missing value never matches. Fix in `ops/intraday_scanner.py`; same check for `not in` if added | test: `[a != 5]` on `[1, NaN, 5]` returns 1 row |
| IA-02 | P0 | **[confirmed]** Journal charges ignore the trade date: `charges()` always takes the newest rate table (`table_for` returns `[-1]`) although `journal_pairs` says it uses the table dated for the trade. Pick the table in force on each trade date; the date-keyed table must exist in `intraday_costs` | test: a 2024 trade and a 2026 trade with different rates give different charges |
| IA-03 | P0 | Journal with no `order_execution_time` column sets every fill time to midnight, so hold time reads 0 minutes and buckets read "09:15-10:00" wrongly. Return NaT and "unknown" instead | test: file without times gives NaN hold and bucket "unknown" |
| IA-04 | P0 | Journal timezone handling: mixed naive and zone-aware stamps, and broker files in IST vs UTC | test: both forms give the same bucket |
| IA-05 | P0 | Journal edge cases: same-second fills ordering, partial fills across days, over-sold position (sell more than bought), duplicate trade ids, symbol case and series suffixes (-EQ) | one hand-checked fixture each |
| IA-06 | P0 | Spikes: `volume_z` when MAD is zero or tiny (thin names) gives NaN; decide and test the floor instead. Check z scaling against a normal sample (target: z ≥ 3 on about 0.13% of bars) | measured spike rate per segment recorded |
| IA-07 | P0 | Run the look-ahead guard (`eval/lookahead.py`, other session's version) on spikes, breadth and stocks in play and register them (T-178 asks 100% of features) | guard passes on all three |
| IA-08 | P1 | Spike study speed: 37 s per day for the profile, 25+ minutes total. Compute the slot profile incrementally (rolling window over sessions) instead of per day | study over 40 sessions runs in under 5 minutes; same numbers as the slow path on 3 days |
| IA-09 | P1 | Run the spike study and record the result, null included, in `docs/AUC_PLAN.md` | `reports/intraday_spikes.json` written |
| IA-10 | P1 | Scanner input hardening: `conditions` of wrong length or non-list, `in` with a scalar, string vs number comparison, size over 500 | each gives a clear `ValueError` (the API turns it into a 4xx) |
| IA-11 | P1 | Scanner timing on a real 500-row state frame with 40 columns, p95 over 100 runs, not just the 2-column test frame | p95 ≤ 1 s, printed |
| IA-12 | P1 | Alerts: first call after a restart re-fires everything that is on; add a "seed without firing" call. Check NaN `range_ratio` and `vwap_z` do not fire | tests for both |
| IA-13 | P1 | Breadth: names with a missing day high or low, halted names (no bar), and a segment label outside large/mid/small | counted as missing, never as flat or as new highs; test |
| IA-14 | P1 | Stocks in play: market part uses the median of all names including illiquid ones. Compare with a liquidity-filtered median on 20 real sessions | difference measured and one rule chosen, written in `docs/INTRADAY_RULE.md` |
| IA-15 | P1 | Wording guard: `entry` is mentioned in its docstring but not in the banned list; decide and align. Scan docs and API field names, not only quoted JS strings | planted word in each place is caught |
| IA-16 | P1 | Guard in the API layer: every statistic returned by a future `/api/i500/*` route passes through `wording.stat` or carries n and interval | contract test fails on a planted bare number |
| IA-17 | P1 | Real-data smoke run of each module on the stored Yahoo bars (not fixtures): no exception, no NaN in a column that promises none | one script, one report |
| IA-18 | P2 | Journal bootstrap with a single trading day or one trade per bucket | interval is None or marked thin, never a crash |
| IA-19 | P2 | Privacy: test that no journal data is written under `data/` or `dist/` and the public export contains no intraday module output | export test |
| IA-20 | P2 | Docs: module docstrings match behaviour (IA-02 shows one that did not); regenerate indexes only after the other session's files are committed | `tests/test_docs.py` passes |
| IA-21 | P2 | Open questions the audit cannot settle: whether the other session wants a single scan/alert state shape; whether the journal needs a browser-side parser instead of a server route | decision recorded in `docs/INTRADAY_PLAN.md` |

Order: IA-01 to IA-05 first (wrong numbers), then IA-06 and IA-07, then the rest.
