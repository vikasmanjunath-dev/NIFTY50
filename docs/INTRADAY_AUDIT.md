# Audit list: intraday backend built 2026-12-20 (spikes, journal, scanner, alerts, breadth, stocks in play, wording guard)

Status: work started 2026-12-25; results in the last section. Two defects below were confirmed by running code (marked **[confirmed]**); the rest are checks still to run.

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

## Extended list (2026-12-25, after reading the code): 100 more, IA-22 to IA-121

| ID | Area | P | Task |
|---|---|---|---|
| IA-22 | Journal | P0 | BOM from Excel exports makes `symbol` column "missing" |
| IA-23 | Journal | P0 | Indian dd-mm-yyyy dates read month-first (05-12 becomes 12 May) |
| IA-24 | Journal | P0 | No closed round trips: by_bucket and overtrading crash on an empty frame |
| IA-25 | Journal | P0 | Fractional quantity silently truncated |
| IA-26 | Journal | P0 | Infinite price or quantity accepted |
| IA-27 | Journal | P0 | Blank symbol becomes a stock called NAN |
| IA-28 | Journal | P0 | Duplicate fills (same trade_id) counted twice |
| IA-29 | Journal | P1 | Series suffix (-EQ) splits one stock into two |
| IA-30 | Journal | P1 | Thousands separators in price rejected |
| IA-31 | Journal | P0 | One order split across lots pays the brokerage cap more than once |
| IA-32 | Journal | P0 | Time-only order_execution_time gets today's date |
| IA-33 | Journal | P1 | Over-sold position reported as open short (document and test) |
| IA-34 | Journal | P1 | Newest-first files without times reverse FIFO order |
| IA-35 | Journal | P0 | Bootstrap over one day gives a zero-width interval that looks certain |
| IA-36 | Journal | P0 | median_hold_min is NaN (invalid JSON) when times are missing |
| IA-37 | Journal | P1 | Over-trading re-entry count when times are missing |
| IA-38 | Journal | P1 | Summary of an empty frame with no columns |
| IA-39 | Journal | P2 | Win share excludes break-even trades (document) |
| IA-40 | Costs | P0 | round_trip treats a misspelt side as short |
| IA-41 | Costs | P0 | Zero or negative quantity or price accepted |
| IA-42 | Costs | P1 | breakeven_pct returns 5% silently when never profitable |
| IA-43 | Costs | P1 | impact_bps divides by zero traded value |
| IA-44 | Costs | P1 | corwin_schultz with one bar or a zero low returns NaN with a warning |
| IA-45 | Costs | P1 | charges accept a negative leg value |
| IA-46 | Costs | P2 | Hand-check GST base against the published schedule line |
| IA-47 | Scanner | P0 | Condition that is not a 3-item list raises TypeError (a 500) |
| IA-48 | Scanner | P0 | `in` with a scalar or string |
| IA-49 | Scanner | P0 | Saved scan without `conditions` raises KeyError (a 500) |
| IA-50 | Scanner | P1 | Saved scan not written atomically |
| IA-51 | Scanner | P1 | Unhashable column name raises TypeError |
| IA-52 | Scanner | P1 | Non-integer page or size |
| IA-53 | Scanner | P1 | CSV export silently truncated at 500 rows |
| IA-54 | Scanner | P2 | Corrupt saved-scan file gives a clear message |
| IA-55 | Scanner | P2 | Saved scan cannot be deleted or listed from the module |
| IA-56 | Alerts | P0 | A NaN spike flag fires (bool(NaN) is True) |
| IA-57 | Alerts | P0 | A stock missing for one bar re-fires when it returns |
| IA-58 | Alerts | P0 | volume_spike and range_expanded never fire on the real state table (no such columns) |
| IA-59 | Alerts | P1 | Restart re-fires everything: add seeding without firing |
| IA-60 | Alerts | P1 | NaN range_ratio and vwap_z never fire (test) |
| IA-61 | Alerts | P2 | Import-time assert vanishes under -O: move to a test |
| IA-62 | Alerts | P2 | Module is not wired to any caller: record the decision |
| IA-63 | Spikes | P0 | Next bar after a gap is treated as the next 5-minute bar |
| IA-64 | Spikes | P0 | Median range from one earlier session can call absorption |
| IA-65 | Spikes | P1 | Duplicate bars produce duplicate flags |
| IA-66 | Spikes | P0 | Volume z floor when MAD is tiny |
| IA-67 | Spikes | P1 | Spike rate on real data by segment |
| IA-68 | Spikes | P1 | Profile speed: 37 s a day |
| IA-69 | Spikes | P1 | Run the study and log the result |
| IA-70 | Spikes | P1 | Empty day input |
| IA-71 | Spikes | P1 | Spikes in the closing slots (source-limited days) |
| IA-72 | Breadth | P0 | Stale or halted names counted as advancers and new highs |
| IA-73 | Breadth | P1 | First bar of the day makes every name a new high and low |
| IA-74 | Breadth | P1 | Segment outside large/mid/small or missing |
| IA-75 | Breadth | P1 | Empty snapshot |
| IA-76 | Breadth | P1 | Duplicate symbols counted twice |
| IA-77 | Breadth | P1 | Missing day high or low counted as not a new high (test) |
| IA-78 | Breadth | P2 | Dispersion with one name is null (test) |
| IA-79 | Play | P0 | Leaders list includes falling stocks and laggards rising ones |
| IA-80 | Play | P0 | Duplicate symbols multiply rows after the volume merge |
| IA-81 | Play | P1 | Empty snapshot and all-missing returns |
| IA-82 | Play | P1 | Missing sector gets no sector part (test) |
| IA-83 | Play | P1 | Stale names ranked as leaders |
| IA-84 | Play | P1 | Liquidity-filtered market median compared with all-name median |
| IA-85 | Wording | P0 | Inflections pass: targets, recommended, recommendation, buys, sells, stop losses |
| IA-86 | Wording | P0 | Multi-line template literals are not scanned |
| IA-87 | Wording | P1 | "entry signal" and "exit signal" named in the docstring but not banned |
| IA-88 | Wording | P1 | stat accepts n = 0.5 and prints n=0 |
| IA-89 | Wording | P1 | stat accepts NaN or infinite interval ends |
| IA-90 | Wording | P1 | Scan server notes as well as front-end strings |
| IA-91 | Wording | P2 | Unicode look-alikes and zero-width characters |
| IA-92 | Feed | P0 | A snapshot or write failure crashes the publisher loop |
| IA-93 | Feed | P1 | Temp file left behind when a write fails |
| IA-94 | Feed | P1 | Latency list grows without bound |
| IA-95 | Feed | P1 | Feed returning duplicate or future bars |
| IA-96 | Feed | P2 | due() across the session end and weekends |
| IA-97 | Ledger | P0 | Grading with no gradable name divides by zero in the scorecard |
| IA-98 | Ledger | P0 | Full-day close depends on row order |
| IA-99 | Ledger | P1 | Snapshot time and timezone validation |
| IA-100 | Ledger | P1 | Tampered ledger is reported by the scorecard (test) |
| IA-101 | Ledger | P2 | NaN can never enter a payload |
| IA-102 | Replay | P1 | store_day write is not atomic |
| IA-103 | Replay | P1 | bar_ends on a corrupt file |
| IA-104 | Replay | P1 | verify_day with a missing day |
| IA-105 | API | P0 | Breadth and play must say how many names are stale |
| IA-106 | API | P1 | Condition values nan and inf |
| IA-107 | API | P1 | Page and size type errors return 4xx |
| IA-108 | API | P1 | Saved-scan errors return 4xx, never 500 |
| IA-109 | API | P1 | Scan CSV states when it is truncated |
| IA-110 | API | P2 | No route returns a bare NaN token |
| IA-111 | State | P1 | Negative or zero expected volume gives no rvol |
| IA-112 | State | P1 | Duplicate tags rows |
| IA-113 | State | P1 | Replay verification over a stored real day |
| IA-114 | Cross | P1 | Run the look-ahead guard over spikes, breadth and stocks in play |
| IA-115 | Cross | P1 | Real-data smoke run of every module |
| IA-116 | Cross | P1 | Every fix logged in BUGS.md with its regression test |
| IA-117 | Cross | P1 | Regenerate indexes once the other session has committed |
| IA-118 | Cross | P2 | Full suite after each group |
| IA-119 | Cross | P2 | README and tracker statement of what changed |
