# Tracker changelog (moved from TRACKER.md)

History up to the split. Current tasks: [TRACKER.md](../../TRACKER.md).

- 2026-11-28: planning system created (goals, blueprint, plan, this tracker section) because success and kill criteria were undefined.
- 2026-11-28: D-005 decided: public snapshot stays; R-03 accepted by owner (terms not read).
- 2026-11-28: T-004 done: publish refuses uncommitted work and failing tests (tested with stand-in tools; not yet run by the real daily task).
- 2026-11-28: T-003 T-005 T-008 T-010 T-016 done. Not yet seen: a real refresh writing the run log, or a real backup (needs T-001's folder). K-1 interval needs at least four date blocks.
- 2026-11-28: T-012 and T-017 done; T-014 parked. The anchor reaches the public site at the next publish.
- 2026-11-28: owner approved backup (iCloud), CI, fresh install, licence. Backup copied and verified identical; a restore onto another machine and a run from the scheduled task are not yet seen. T-006 done when a GitHub run passes.
- 2026-11-28: T-014 done (owner asked). app.js now imports ui.js. T-007: job file passes plutil; not installed, needs the owner.
- 2026-11-28: T-006 done: first GitHub test run passed (run 46146821439).
- 2026-11-28: T-007 done: LaunchAgent installed (owner asked). First start failed (exit 78) with the log on the Desktop; log moved to ~/Library/Logs. Triggered run: exit 0, 60 price series, iCloud backup made. A scheduled (not triggered) run is not yet seen.
- 2026-11-28: audit round: T-018 fixed; public export and tracked files show no emails or tokens (the job file carries the local user path).
- 2026-11-28: T-019 done before any forecast matured, so no published score was affected.
- 2026-11-28: seen working from the scheduled publish: refresh, iCloud backup, publish guard, ledger anchor on the live site. Still unseen: a calendar-triggered launchd run (weekdays).
- 2026-11-29: quant/intraday lens added (D-006, M7, T-020…T-026). Reconciled: 438 tests pass, 0 unpushed, 3/60 forecast dates, last refresh ok 2026-11-28.
- 2026-11-29: T-020 passed KR4.1 on first run (pinball 6.3% below EWMA, CI below zero, coverage 79.5%). Gate open for T-021.
- 2026-11-29: T-021 T-022 T-023 done. First live bands recorded for 2026-11-27 (50 names); none matured. Excluded from the public snapshot (R-09).
- 2026-11-29: T-026 done. Built on Fri 27 Nov inputs and seen at phone width; the real pre-09:00 run has not happened (weekend). No gap model or direction; holidays not detected.
- 2026-11-29: T-024 done: local calculator (share count for a chosen rupee risk); not in the hosted export.
- 2026-11-29: T-025 done (1.27 GB streamed, 12 KB kept; 58 symbols, TATAMOTORS absent; every symbol's busiest half hour is the first). Morning job com.stm.preopen installed and triggered (weekend exit); first real run pending.
37. Web: other stocks of the same sector on each stock page; sector table as CSV (checked on a local copy).
- 2026-11-30: T-027: audit found the hosted copy froze ages and past meetings (B-25 to B-27); fixed.
- 2026-11-30: T-028: audit of newer pages, headers, missing-file and error pages; fixed B-28 B-29.
- 2026-11-30: T-029: contrast and touch-target fixes (B-30 B-31).
- 2026-11-30: T-030: offline wording and cached shim (B-33 B-34).
- 2026-11-30: T-031: live check retries (B-35).
- 2026-11-30: T-032: CSV encoding for Excel (B-36).
- 2026-11-30: T-033: page sweep; saved-data and amount limits (B-37 B-38).
- 2026-11-30: T-034: CI and serving-feature freshness (B-39 B-40).
- 2026-11-30: T-035: hosted status ageing and forecast re-read (B-41 B-42).
- 2026-11-30: T-036 T-037: replay of the last year, two price-history corrections (B-43).
- 2026-11-30: T-038: range-width study, current method kept.
- 2026-11-30: T-039: stock-page wording, weekly replay, no-restart server.
- 2026-12-01: T-040: price spot-check against NSE.
- 2026-12-01: T-041: missing session added (B-44).
- 2026-12-01: T-042 T-043 T-044: lagging-stock row, restore rehearsal, accessibility.
- 2026-12-01: T-045 T-046: dropped-session guard, Today labels, appearance setting.
- 2026-12-01: T-047: error screen and plain paths (B-49).
- 2026-12-01: T-048: forecast cards and hints (B-50).
- 2026-12-01: T-049 T-050: tickers and audit.
- 2026-12-01: T-051: Ask page and empty states.
- 2026-12-01: T-052: due dates and section jumps.
- 2026-12-01: T-053: Compare rows and error sweep.
- 2026-12-06: audit after a week: 8 forecast dates. Fri 4 Dec lost to late Yahoo prices (7 bars empty), recorded on 6 Dec from data to 4 Dec, before any outcome existed. 3 Dec refresh ran 74 min on slow NSE calls. T-054 done (bugs B-52, B-53). First graded 5-day: 133 forecasts, accuracy 63%, AUC 0.58 (too early).
- 2026-12-08 T-057 B-55: pre-open retry. Scorecard at 7 Dec: 190 graded 5-day, 4 dates, 63% right, AUC 0.61, 97% inside the 90% range; too few dates to judge.
- 2026-12-09: 10/60 dates. Graded 5-day: 240 over 5 dates, 62% right, AUC 0.62, 97% inside the 90% range. 00:47 run: India VIX download failed once (19:07 run was clean). T-057 live run not yet observed.
- 2026-12-11: B-58 fixed: Ask returned years-old results filings as the latest. Newest results filing in top 5: 0/54 before, 46/54 after; record date 7/16 before, 16/16 after; 489 tests.
- 2026-12-14: T-066 to T-087: results, delivery and flows current again (B-63); company cards; public-copy extras; accessibility and phone sweeps.
- 2026-12-14: T-088 to T-108: accuracy audit of the company figures; two wrong quarters and several display and safety defects fixed (B-65).
- 2026-12-15 T-127 B-69: pre-open run holds off idle sleep. Not yet seen on a live morning.
- 2026-12-15: planned the Nifty 500 expansion (M10–M13, T-128…T-155, D-007…D-010, R-12…R-17); owner asked for wider coverage, more daily insight and better accuracy.
- 2026-12-15 M10 done: 3.64M rows 2020 to 14 Dec (106 MB), 99.4% of members current (missing: 3 REITs, not equity series). Price check 99.32% of 2,057 stock-days, 58/58 action days (KR6.3 met, K-6 passed). A-08 false, so adjustment uses NSE's action list. Fixed while checking: split and bonus on one day counted once; preference-share bonus applied to the share price. 175 days quarantined.
- 2026-12-16 M10 audit (B-70): date-aware renames, funds out of the universe (1,515 names, 736-750 a day), real crashes kept, 72 days quarantined. Price check 99.42%.
- 2026-12-17 M11 done: frozen Nifty 50 5-day model on 409 unseen stocks, 2022-01 to 2025-12-15 (rule `docs/UNSEEN_RULE.md` committed first). AUC large 0.674, mid 0.662, small 0.657 (intervals all above 0.635): KR7.1 met, K-5 removes no segment. Announced dates (97% of names found) add 0.009 to 0.014, intervals above zero: adopted for the 500 track. Full feature build 64 s, 3.5 GB peak. Last 12 months still unopened.
- 2026-12-17 M11 audit: no scored stock was in the training history; the score beats 'volatility stays as it is' (0.600 to 0.607) by 0.05 to 0.06; every year 0.609 to 0.707. Caveat reported, not hidden: ranking stocks within one day is weaker (0.593 to 0.606), so part of the pooled 0.66 is market-wide timing. Pooled AUC is what KR7.1 defines; per-day ranking is shown beside it.
- 2026-12-17 M12 done (KR7.2: six candidates under a rule written first): pooled, range, market/sector and microstructure rejected; QLIKE level adopted; adaptive 90% ranges cover 90.1 to 90.3% in every segment (KR7.3 met).
- 2026-12-17 M13 built (11 of 12): measures (move split, gap and intraday, surprise, relative volume and trades, close versus VWAP, delivery, 52-week distances: 14), breadth by segment, unusual-moves list in neutral wording, stock page, screener with CSV, own ledger `vol_ledger500.jsonl` (first entry for 2026-12-16, 438 stocks), 500-track refresh steps after the Nifty 50 forecast (one chain run about 9 minutes; ten timed runs still to collect), public copy keeps Nifty 50 only. Known simplifications: live ranges use the static calibration (adaptive needs a prediction history); filings are gathered for the Nifty 50 only; board-meeting dates for the 500 refresh daily for index members.
- 2026-12-17 T-150 done: two simple rankings on mid and small caps, weekly, after costs: no evidence (net excess negative in all four confirm tests). Nothing built.
- 2026-12-17 500-ledger audit: rerun records nothing twice, chain verifies, grading path proven on the 500 bar schema (new test) before the first forecasts mature (2026-12-24). Known: the 500 ledger joins the backup one day late (backup runs before the 500 steps).
- 2026-12-17 audit of the Nifty 500 pages (B-72 to B-74) and of Compare: validation, quarantine, missing values, stale answers and CSV quoting fixed; Compare checked in the browser with no defect found. 562 tests.
- 2026-12-17 Live 500 ranges now adaptive per segment (candidate 5); the 500 ledger is added to the day's backup; same-day filings (423 stocks) shown on unusual moves. M12 rerun after the refactor: coverage and QLIKE identical, dev AUCs 0.0007 higher from refreshed meeting dates, every decision unchanged; the report in `docs/AUC_PLAN.md` stands.
- 2026-12-18: planned the intraday track (M14–M17, T-159…T-204, 283 h P50, O8, KR8.1–KR8.6, K-7 K-8, D-011…D-014, R-18…R-25, A-12…A-17) from references on NSE time-of-day patterns, candlestick evidence under data-snooping control, and SEBI loss and regulatory material. Owner asked for intraday features from volume, candlesticks, 3/5/15-minute and daily bars, and time of day.
- 2026-12-18: intraday data probed and collected (T-159, T-160, T-163, T-170 done): Yahoo serves all 497 names at 5m and 15m for 60 sessions and 1m for 7; 64 MB stored; 482 of 497 names have ≥99.5% of 5-minute bars outside the last 15 minutes; summed intraday volume is 95.3% of NSE daily volume. A-12 false for Yahoo. Added T-205, T-206; total 290 h P50.
- 2026-12-18: daily Yahoo collection added to the refresh order (T-206 done): `scripts/daily_refresh.py` now runs `fetch_intraday_yahoo.py` for 1m (7d), 5m (60d) and 15m (60d) after the 500-stock steps, each with a 600 s limit; a failure is listed in the run log and never stops the forecast. 1m is the interval a missed day cannot refill (Yahoo keeps 7 sessions).
- 2026-12-18: T-161, T-166, T-205 done: `data/intraday_bars.py` (375/125/75/25-bar sessions, 1m→3m/5m/15m resample, completeness, closing flag), `eval/intraday_stats.py` (Wilson, BH-FDR, day-block bootstrap, day permutation, purged walk-forward; null family gives ≤10% raw and ≤2 of 40 after FDR, planted effect found). Closing-gap finding: 5m closing slots are complete only from 2026-12-07 (before: 56% of stock-days); 1m cannot refill older days, so those days carry `closing_complete=False` and stay out of closing studies (`reports/intraday_closing_gap.json`). Walk-forward bug fixed in-session: `min_train` now counts after the purge.
- 2026-12-20: built and tested (T-188 `features/intraday_play.py`, T-189 `features/intraday_breadth.py`, T-190 `ops/intraday_scanner.py`, T-191 `ops/intraday_alerts.py`, T-192 `features/journal_pairs.py` + `journal_summary.py`, T-198 `ops/wording.py`) and `features/intraday_spikes.py` for T-177 (study still to run). Backend only: the pages that show them are M17. Two collisions with the parallel session fixed: I had overwritten its `eval/lookahead.py` guard (restored), and my T-186 alignment study duplicated `run_trend_study.py` (removed; the contradicting run is logged in `docs/AUC_PLAN.md`).
- 2026-12-23: planning files reconciled with the repo (M18–M20, T-211–T-219, D-015–D-017, R-26–R-29). Why: progress line still showed M15–M17 at 0; refresh p95 138 min against 45; 3 of 20 data dates recorded after the next open; files changed under a running publish. A-02 false. 820 tests passed (tree had another session's uncommitted edits).
- 2026-12-23: T-211, T-212, T-214 done; T-213 built; T-203 restarted at 0 of 10 (B-94 opening-bar volume). M19 target unchanged: ten sessions from 2026-12-24 end about 2027-01-08 `[A]`.

- 2026-12-25: planned Quant Lens (O9, M21–M25, T-220…T-238, D-018…D-021, R-30…R-34) at the owner's request. Seen the same day: the 12-24 19:13 refresh ran to 12-25 12:44 and failed; no 12-24 forecast yet; 833 tests pass; 8.8 GB disk free.

- 2026-12-25: year plan added at the owner's request: `docs/BRAINSTORM.md` (183 ideas), goals 2027, M26–M39, T-239–T-345 (107 tasks, 530 h P50; 34 P0, 40 P1, 26 P2, 7 P3), D-022…D-027, R-35…R-44. Probes on data to 2024 changed KR9.2 and KR9.3, showed A-20 false (portfolio back-test already used 2025–26) and removed the insurer-staleness caveat. Nothing committed.

- 2026-12-25 (round 2): simulated whether targets can be judged (K-1 false alarm about 15–20%, S-1 pass about 13%, both left unchanged); KR1.4, KR9.2, KR10.1, KR10.2, KR11.2, S-2 and the R3 rollback reset before any result; files and check command on T-220…T-345; Q1 weeks regenerated at ≤22 h; T-346…T-348, D-028, R-45.
- 2026-12-25 (round 3): run log read. The forecast step failed in 0 of 22 failed runs; 14 failed only on side steps (those can still be model inputs, e.g. India VIX, 12). 12-24 run: asleep on battery, 1,051 min. T-244, T-245, T-247 rewritten, T-247 moved to week 12-28; T-254, T-275, T-323 point at code that already exists; D-029.
- 2026-12-25 (sync): 2026-12-24 forecast recorded (6 of 50 bars from the NSE file, Yahoo's were empty); T-239 done. Fixed B-98 to B-100 in the uncommitted refresh work. 890 tests pass in 96 s. Open tasks listed in docs/reports/OPEN_TASKS_2026-12-25.md.
