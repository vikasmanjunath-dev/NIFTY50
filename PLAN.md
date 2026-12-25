# Plan (order and timing)
Goals: [goals.md](goals.md). Design, risks, decisions: [blueprint.md](blueprint.md). Task state: [TRACKER.md](TRACKER.md#execution-tracker). History: [docs/PLAN.md](docs/PLAN.md).

## Milestones
Done: M0 foundation, M1 walking skeleton, M2 MVP (forecaster, web app, snapshot). Current sequence: the year plan 2027 below.

| M | Goal | Tasks | Exit criteria (testable) | P50 / P90 h (+20% buffer on P90) | Risks | Demo |
|---|---|---|---|---|---|---|
| M3 Safe | nothing irreplaceable or unlawful exposed | T-001…T-004 | restore of ledgers verified; D-005 recorded; publish refuses a dirty tree | 10 / 15 (18) | R-02 R-03 R-04 | restore + refused publish |
| M4 Unattended | record grows without attention | T-005…T-008 | 10 consecutive trading days recorded; failure is visible | 14 / 21 (25) | R-05 R-06 | run log |
| M5 Evidence | judge the model | T-009…T-012 | KR1.1 met; report with uncertainty | 11 / 17 (20) | R-01 | 2027-03-31 review |
| M6 Upkeep | maintainable | T-013…T-016 | CI green; app.js split; fresh install works | 14 / 24 (29) | R-07 | CI run |

| M7 Intraday risk | next-session range and sizing, if evidence holds | T-020…T-026 | KR4.1 passes, or K-4 recorded and track closed | 20 / 30 (36) | R-09 R-10 R-11 | band beside ATR on a stock page |

## Round of 2026-12-14: M8 and M9 (22 tasks, T-066 to T-087)

| M | Goal | Tasks | Exit criteria (testable) | Why first |
|---|---|---|---|---|
| M8 | Current data and a tidy public copy | T-066 to T-075 | every source shows a current date or a stale flag; export test passes | wrong inputs undermine everything built on them |
| M9 | Show the collected data; every screen works on a phone and by keyboard | T-076 to T-087 | each feature seen in the browser; scripted sweeps pass | needs M8's data |

Accuracy audit of 2026-12-14 (T-088 to T-107, under M9): every figure the new screens show is checked against its source; order is correctness, then staleness, then wording, then upkeep.

Second audit round (T-109 to T-126, under M9): older history, a second provider, the public copy ageing, refresh efficiency and damaged inputs.

Rules: one task, one or more small local commits on `main`; tests with each change; nothing is pushed or published without the owner's say-so.

## Round of 2026-12-15: Nifty 500 (M10 to M13, T-128 to T-156)
| M | Goal | Tasks | Exit criteria (testable) | P50 / P90 h (+20%) | Risks | Demo |
|---|---|---|---|---|---|---|
| M10 Data | correct prices for every member | T-128…T-134 | KR6.3 and KR6.1 data half met | 30 / 45 (54) | R-12 R-13 R-15 | price check report |
| M11 Unseen test | how good is today's model on 450 new stocks | T-135…T-137, T-156 | KR7.1 reported per segment | 10 / 15 (18) | R-14 R-16 | one table |
| M12 Accuracy | improve, or record that nothing did | T-138…T-143 | KR7.2 KR7.3 | 24 / 40 (48) | R-16 | AUC_PLAN rounds |
| M13 Daily insight | explain the day, across 500 | T-144…T-155 | KR6.1 KR6.2 KR7.4 | 34 / 50 (60) | R-09 R-15 R-17 | screener, breadth, stock page |

Red-team (fixed): 1 the 5-day model needs results dates, held only for 50 names → T-156 · 2 "never used" stocks share dates and market with the training set → report as cross-sectional evidence, not forward proof · 3 filings search over 500 names is 10× embedding work → out of scope; the Ask page stays on Nifty 50 · 4 a 2019 start covers one crash only → say so beside every long-run figure · 5 the second source can share the same adjustment error → T-129 also checks the NSE action list.

Order: M10 → M11 → (M12 and M13 in parallel; M13 descriptions need only M10). Gates: K-6 after M10, K-5 after M11. Targets: M10 2027-01-15, M11 2027-01-31, M12 2027-03-15, M13 2027-03-31. Rollback: the 500 track is separate files behind one switch; removing it leaves the Nifty 50 app unchanged. Slip > 20% → ADR and re-plan. Capacity: A-04; about 98–150 h of build, assistant-built.

## Round of 2026-12-18: Intraday track (M14 to M17, T-159 to T-204)
Detail and weekly schedule: [docs/INTRADAY_PLAN.md](docs/INTRADAY_PLAN.md) §10. Goals O8, KR8.1–KR8.6, K-7, K-8.
| M | Goal | Tasks | Exit criteria (testable) | P50 / P90 h (+20%) | Risks | Demo |
|---|---|---|---|---|---|---|
| M14 Data | bars for 500 names and a research harness | T-159…T-170, T-205, T-206 | 497-name bars collected daily; synthetic null ≤5% false discoveries; rule committed before any study | 65 / 98 (117) | R-19 R-20 R-22 | quality report |
| M15 Engine | volume and range clocks, look-ahead suite, snapshot job | T-171…T-182 | KR8.2, KR8.3 reported; KR8.5 at 100%; snapshot p95 ≤20 s | 84 / 126 (151) | R-21 R-24 | volume and range study tables |
| M16 Patterns | pattern ledger, timeframes, scanner, journal, replay | T-183…T-194 | KR8.4 published with classes; scanner p95 ≤1 s | 84 / 126 (151) | R-20 R-23 | evidence ledger |
| M17 Launch | panels, hardening, ten graded sessions | T-195…T-204 | KR8.6; K-7 and K-8 verdicts written | 57 / 86 (103) | R-18 R-23 | local product walk-through |
Totals 290 / 435 (522) h. Order: M14 → M15 → M16 → M17 (the owner's source decision is off the critical path: Yahoo bars are already collected; a broker token only adds depth). Targets: M14 2027-01-15, M15 2027-02-12, M16 2027-03-12, M17 2027-03-31. Gates: K-7 on 2027-02-15, K-8 at T-204. Rollback: everything lives in new `intraday` files behind one switch; the daily tracks and the public copy are untouched (D-014).

## Round of 2026-12-23: M18 to M20 (T-211 to T-219)
| M | Goal | Tasks | Exit criteria (testable) | P50 / P90 h (+20%) | Risks | Demo |
|---|---|---|---|---|---|---|
| M18 Record integrity | every trading day recorded in time, from committed code | T-211…T-216 | 10 consecutive trading days recorded before the next open; refresh p95 ≤45 min over them; guard test fails a mid-run edit | 10 / 15 (18) | R-06 R-26 R-27 | forward report with both counts |
| M19 Verdicts | judge on the rules already written | T-009, T-011, T-203, T-204, T-217 | K-2 on 2027-01-31; K-7 on 2027-02-15; S-1, K-1 and KR8.x on 2027-03-31 | 9 / 13 (16) | R-01 R-28 | written verdicts |
| M20 After verdicts | upkeep and what the verdicts unlock | T-218, T-219 | ledger restored on a second machine; tracker history moved out | 2 / 3 (4) | R-02 R-07 | restore |

Targets: M18 2027-01-15 (10 trading days after the fixes), M19 2027-03-31, M20 2027-04-30. Critical path (calendar-bound; T-211 first, because every missed day costs a day of evidence):
```mermaid
flowchart LR
  T211[T-211 stay awake] --> T216[T-216 alert] --> M18{10 timely days}
  T212[T-212 publish guard] --> M18
  T214[T-214 VIX retry] --> M18
  T215[T-215 step times] --> M18
  T213[T-213 timely flag] --> K2[T-217 K-2] --> V[T-011 verdict]
  M18 --> K2
  T203[T-203 ten sessions] --> T204[T-204 verdicts]
```

## Round of 2026-12-25: Quant Lens (M21 to M25, T-220 to T-238)
Design: [blueprint.md §17](blueprint.md). Goals O9. Studies run offline; nothing on screen changes before the K-2 check (T-217, 2027-01-31).

| M | Goal | Tasks | Exit criteria (testable) | Window | P50 / P90 h (+20%) | Risks | Demo |
|---|---|---|---|---|---|---|---|
| M21 Rules and facts | definitions fixed, inputs audited, exact metrics | T-220…T-224 | rule file committed before any study; truncation tests pass; input report written | 01-11 to 02-26 | 30 / 42 (50) | R-31 R-33 | one stock's facts in a terminal |
| M22 Risk engine | loss, beta and co-movement methods chosen by test | T-225…T-229 | KR9.2 KR9.3 verdicts; holdout opened once | 01-11 to 02-12 | 28 / 42 (50) | R-30 R-32 | study table |
| M23 Daily build | numbers produced and recorded each evening | T-230…T-232 | 5 evenings in a row; step ≤180 s; loss ledger graded once | 02-22 to 03-12 | 17 / 24 (29) | R-33 R-34 | API response |
| M24 Screens | stock, mix, compare | T-233…T-235 | KR9.1; no overflow at 375 px; keyboard use | 03-01 to 03-26 | 22 / 32 (38) | R-30 | browser walk-through |
| M25 Proof | recompute, wording, usability | T-236…T-238 | KR9.4 KR9.5; export holds no quant file | 03-29 to 04-23 | 14 / 20 (24) | R-30 R-31 | owner test |

Total 111 / 160 (192) h; at ~22 h a week (A-15) about 9 weeks of build inside a 16-week window. Buffer is the gaps: 01-31 gate, 03-31 verdict (M19 has priority).

```mermaid
flowchart LR
  T220-->T222-->T223-->T224
  T221-->T223
  T220-->T225-->T226-->T229
  T223-->T227-->T229
  T225-->T228-->T229-->T230
  G{K-2 passed 01-31}-->T230-->T231
  T230-->T232-->T233-->T234-->T235-->T236-->T237-->T238
```
Parallel lanes: T-226, T-227, T-228 (separate files). Critical path: T-220 → T-225 → T-228 → T-229 → T-230 → T-232 → T-233 → T-238.
| Red-team gap | Fix |
|---|---|
| pooled exceedance can pass while losses cluster on the same days | T-225 also tests the daily count of exceedances across stocks, resampling whole dates |
| 50 stocks move together, so 60 ledger sessions are far fewer than 3,000 observations | forward verdicts quote dates and interval; none before 250 sessions |
| pre-2021 history is today's members only | loss study reported with and without it (T-226) |
| a K-2 failure would also hold back exact facts that need no forecast | owner may release M21 facts alone by decision record |
| the only usability tester helped define the screens | T-238 asks for one second person if the owner can name one; else recorded as a limit |

**Release:** behind `serve.py --quant` until T-237 passes, then default; local only. **Rollback:** drop the flag and the build step; no existing file or ledger changes. **Comms:** tracker changelog line per milestone.
**Ready:** formula, window, min n, files and pass check named. **Done:** test seen failing then passing, value checked on real data, docs regenerated. **Change control:** slip >20% of a milestone → decision record and replan; if K-2 fails, M23 onward pauses.

## Year plan 2027 (M26 to M39, T-239 to T-345; with M18 to M25 already open)
**Open risk found 2026-12-25:** the portfolio page's mix volatility runs about 23% low (holdout); fix with T-234.
**Status 2026-12-25** (detail in [TRACKER.md](TRACKER.md#execution-tracker)): M26 2/4 · M27 5/12 · M28 1/9 · all other 2027 milestones 0. Done early: T-241, T-243, T-245 to T-247, T-253, T-346. Behind: nothing is past its date.
Goals [goals.md](goals.md) · ideas [docs/BRAINSTORM.md](docs/BRAINSTORM.md) · design [blueprint.md](blueprint.md) §17, §18. Sequence by D-023: record, then trust, then product, then breadth.
Dates are 2027 unless shown. Task ids per milestone are contiguous in [TRACKER.md](TRACKER.md#execution-tracker) except upkeep.

| M | Goal | Tasks (count) | Exit criteria (testable) | Window | P50 / P90 h (+20%) | Risks | Demo |
|---|---|---|---|---|---|---|---|
| M26 | Week 0 rescue | T-239… (4) | the 12-24 record saved; tree clean; ≥10 GB free | 12-26 to 12-31 | 5 / 7 (8) | R-06 R-34 | a timely row in the forward report |
| M27 | Reliability and data trust | T-243… (14) | 20 sessions in a row recorded before the open; refresh p95 ≤45 min; nightly price check live | 01-04 to 02-26 | 60 / 87 (104) | R-06 R-34 R-39 | health command and run log |
| M28 | Evidence engine | T-255… (9) | kept-promise scoreboard live; every report has a register row | 01-04 to 03-26 | 43 / 62 (74) | R-37 R-41 | scoreboard page |
| M29 | First verdicts | T-263… (6) | K-2, K-7, S-1, K-1 and KR8.x written with numbers | 01-31 to 04-09 | 18 / 26 (31) | R-01 R-28 | verdict table |
| M30 | Mix workbench | T-269… (14) | holdings to risk view ≤2 min; mix ledger running | 04-05 to 06-25 | 82 / 119 (143) | R-30 R-36 | own-holdings walk-through |
| M31 | Events and filings | T-282… (10) | calendar and morning brief in daily use | 05-03 to 07-30 | 54 / 78 (94) | R-31 R-36 | brief for a results week |
| M32 | Explain and learn | T-292… (9) | every measure explained; two outside readers pass | 07-05 to 09-24 | 50 / 72 (86) | R-30 R-35 | comprehension test |
| M33 | Nifty 500 panels | T-301… (7) | ≥475 names; per-segment loss verdict | 07-05 to 09-30 | 40 / 58 (70) | R-14 R-36 | screener |
| M34 | New data spikes | T-308… (7) | a build-or-drop ADR per source | 06-07 to 08-31 | 32 / 41 (49) | R-36 R-43 | spike notes |
| M35 | Intraday year-end | T-314… (7) | E3 verdict on 12 months; keep-or-cut ADR | 07-05 to 10-29 | 30 / 44 (53) | R-20 R-39 | study table |
| M36 | Model lifecycle | T-321… (5) | annual keep, replace or retire decision | 10-04 to 11-26 | 26 / 38 (46) | R-01 R-37 | challenger record |
| M37 | Distribution, privacy, legal | T-326… (7) | terms read; written view filed; clean install ≤30 min | 07-05 to 10-29 | 29 / 42 (50) | R-03 R-09 R-40 | second-machine install |
| M38 | Year close | T-343… (3) | every KR and K rule has a verdict; 2028 plan | 12-01 to 12-31 | 14 / 20 (24) | R-35 | annual review |
| M39 | Upkeep and red team | T-333… (10) | quarterly red team done; suite green | all year | 57 / 83 (100) | R-07 R-42 R-44 | bug list |

### Quarters
| Q | Theme | Ships | Gate at the end | New P50 h |
|---|---|---|---|---|
| Q0 (last week of 2026) | rescue | timely record, disk room | tree clean | 5 |
| Q1 | the record and the numbers can be trusted | reliability, scoreboard, Quant Lens rules, studies, first build | 03-31: S-1 / K-1; re-baseline | 117 + M21–M24 |
| Q2 | the user sees their own risk | Quant Lens screens, mix workbench, calendar | 06-30: K-12 usage | 136 + M25 |
| Q3 | understand, and widen | explanations, journal, 500, data spikes, legal | 09-30: K-14, M34 gate | 177 |
| Q4 | decide what survives | intraday E3, model review, annual verdict, 2028 plan | 12-31 | 40 |
Upkeep (M39, 57 h) is spread over the year.

### Q1 week by week (from task hours and dependencies; cap 22 agent h a week, A-15; ✅ tasks count 0 h)
| Week of | Tasks | Agent h |
|---|---|---|
| 12-28 | T-239 ✅, T-240, T-241 ✅, T-242, T-247 ✅ | 0 |
| 01-04 | T-243 ✅, T-244 ✅, T-245 ✅, T-346 ✅ | 0 |
| 01-11 | T-220 ✅, T-221 ✅, T-222 ✅, T-225 ✅, T-261 | 1 |
| 01-18 | T-223 ✅, T-226 ✅, T-227 ✅ | 0 |
| 01-25 | T-228 ✅, T-229 ✅, T-246 ✅, T-249 ✅ | 0 |
| 02-01 | T-248, T-250 ✅, T-251 ✅, T-253 ✅, T-263 | 7 |
| 02-08 | T-252 ✅, T-254 ✅, T-255 ✅, T-256 ✅, T-264 | 1 |
| 02-15 | T-257 ✅, T-258 ✅, T-259 ✅, T-262 | 3 |
| 02-22 | T-224, T-230 ✅, T-260 ✅ | 8 |
| 03-01 | T-231 ✅, T-232 ✅, T-233 ✅, T-265 | 3 |
| 03-08 | T-234 ✅, T-235 ✅ | 0 |
| 03-29 | T-266, T-267, T-268 | 13 |

Fixed gates: **K-2 01-31** · **K-7 02-15** · **S-1, K-1 03-31**. Owner actions first week: record 12-24, commit, disk approval. If M24 slips past 03-31, M25 keeps its 04-23 end only if T-236 starts by 04-05.

### Releases (each behind a flag until its exit test passes; rollback = flag off, ledgers untouched)
| Release | By | Contents | Rollback trigger |
|---|---|---|---|
| R1 trustworthy record | 02-26 | M26, M27 | two missed days in a week |
| R2 Quant Lens | 04-23 | M21–M25, M28 | recompute mismatch |
| R3 your mix | 06-25 | M30 | own-mix breaches above 22% over 40 sessions (correct method: under 1%) |
| R4 calendar and learning | 09-24 | M31, M32 | wording or comprehension failure |
| R5 wider market | 09-30 | M33 | segment verdict fails |
| R6 year-end review | 12-31 | M35, M36, M38 | — |

### Capacity and buffer
| Item | Hours |
|---|---|
| New tasks (112) P50 | 540 |
| Already planned (M21–M25, open M18–M20) P50 | 120 |
| Total P50 / P90 | 652 / 946 |
| With 20% buffer on P90 | 1135 |
| Agent capacity, 52 weeks × 22 h (A-15) `[A]` | 1144 |
| Spare after buffer | 9 h (1%): the year is full; add only by cutting |
P90 = 1.45 × P50 `[A]`. Binding limits are calendar (forward data) and owner time (A-04, ~5 h a week; at most 3 owner actions open), not agent hours. Budget ₹0; the only possible spend (small computer, adviser, licensed data) needs a decision record.

```mermaid
flowchart LR
  M26-->M27-->M28-->M29
  M27-->M21M25[M21-M25 Quant Lens]-->M30-->M31-->M32
  M21M25-->M33
  M29-->M36-->M38
  M30-->M37-->M38
  M34-->M38
  M35-->M38
```
Critical path: M26 → M27 → M21–M25 → M30 → M32 → M38. Parallel lanes: evidence (M28, M29, M36) · product (M30–M32) · breadth (M33, M34) · intraday (M35) · upkeep (M39).

### Communication
Tracker changelog each session · one verdict table per gate · quarterly re-baseline (T-268) · nothing announced publicly without T-331.

### If less capacity turns up (new tasks plus M21–M25, P50)
| Case | Agent h a week | What gets done by 12-31 | Dropped |
|---|---|---|---|
| Full | 22 | all 643 h | nothing, but no room for new ideas |
| Half | 11 | record and verdicts 122 h, Quant Lens 111 h | mix workbench partly; calendar onward |
| Quarter | 5 | record and verdicts 122 h | every new screen |
Order of protection: record → verdicts → Quant Lens → mix workbench → the rest (328 h). Past pace is bursty (602 commits, mostly between 11-27 and 12-23), so weekly hours are the weakest assumption `[A]`.

Parked to fit capacity (⏸ in the tracker, 10 h): insider-disclosure spike and index-range study. Hours above exclude parked tasks; counts include them.

### Red-team pass on the year plan
| Gap | Fix |
|---|---|
| plan assumes agent sessions happen weekly; none are scheduled | each week starts from the next-5 list; two empty weeks → re-baseline |
| features could ship while the record still has holes | M30 may not start unless T-247 is done and timely rate ≥90% in March |
| forward tests of mix loss cannot mature before year end if M30 slips past June | ledger (T-279) is built first inside M30 |
| owner is the sole tester | T-299 needs two others; if none, KR12.1 is reported as unmet |
| many studies on the same history | register (T-258), one holdout each, forward record decides |
| summer breadth work competes with maintenance | M34 spikes are time-boxed and droppable first |

### Cut order when capacity or a gate forces it
M34 → intraday beyond T-314 and T-317 → M33 screens → M32 journal and trade book → M31 flags. Never cut: M27, ledgers, recompute audit, wording tests.

### Quarterly re-baseline template (T-268; first use after the S-1 / K-1 verdict, T-266, due 2027-03-31; not yet done)
Fill from measured output only. Do not fill it before T-266 has a verdict.

| Step | Record |
|---|---|
| verdicts | S-1, K-1 and KR1.3 with intervals, quoted from `python3 scripts/forward_report.py` |
| milestones M26 to M39 | one row each: planned end, state, new end, reason (tasks and hours done against planned) |
| capacity | agent and owner hours used against A-15 and the buffer |
| risks | R-35, R-36, R-38 and any risk triggered in the quarter |
| BRAINSTORM verdicts | each BI row changed: old verdict, new verdict, evidence; cut rows that the cut order removes |
| changelog | in `TRACKER.md`, one line per moved milestone, written as `- YYYY-MM-DD quarterly re-baseline: Mnn <old date> to <new date>, <reason>` |

## Dates
2027: see the year plan above (R1 02-26 · R2 04-23 · R3 06-25 · R4 09-24 · R5 09-30 · R6 12-31). Gates: K-2 01-31 · K-7 02-15 · S-1/K-1 03-31 · K-12 06-30 · K-14 09-30 · S-2 12-31.
Earlier rounds, kept as history:
M3 by 2026-12-05 · M4 by 2026-12-19 · M5 review 2027-01-31 (interim), 2027-03-31 (final) · M6 any time after M4.
Capacity `[A]` A-04: ~5 h/week → M3 alone is 18 h against 1 week to 2026-12-05, and M3+M4 are 43 h ≈ 9 weeks. The dates hold **only if** assistant sessions do the build tasks and the owner does T-001, T-002, T-007 (4 h) in time.

M7: T-020 study by 2026-12-31 is the gate; nothing else in M7 starts if it fails. T-025 waits for the owner. KR4.2 needs 40 sessions after T-023 (calendar-bound).

## Critical path
```mermaid
flowchart LR
  T001-->T004-->T005-->T006
  T002-->T003
  T005-->T008-->T009-->T010-->T011
  T005-.->T012
  T013-->T014
  T015
  T020-->T021-->T022
  T020-->T023-->T024
  T025
  T026
  T016
```
Parallel lanes: safety (T-001–T-003) · automation (T-004–T-008) · upkeep (T-013–T-016). Calendar-bound: T-009 cannot be accelerated.

## Release, rollback, comms
Release = commit on `main` with tests green, then publish. Rollback: revert commit and republish, or restore Vercel's previous deployment. Comms: change line in the tracker.

## Rules
Ready: files, command and pass/fail check named. Done: tests pass **and** behaviour observed; docs regenerated; BUGS/LOG updated.
Change control: a milestone slipping > 20% of its duration → decision record in blueprint and replan. Budget ₹0.

## Red-team pass
| Gap | Fix |
|---|---|
| 60 dates of overlapping 5-day outcomes give a wide AUC interval, so K-1 can fire or pass by luck | T-010 reports the interval; S-1/K-1 verdicts quote it |
| 20-day model has no forward target | not judged before 2027-06: too few separate periods |
| record has holes if the Mac sleeps | T-007, T-008 |
| daily task publishes half-done work | T-004 moved into M3 |
| dates exceed stated capacity | dependency on assistant sessions made explicit above |

| M7: ATR alone is an easy baseline | KR4.1 uses the best of three baselines |
| M7: this history has been searched many times | one pre-set variant in T-020; the forward record (KR4.2) decides |
| M7: corporate actions and bad prints distort high/low | T-020 drops FAIL bars and reports results with and without ranges above 15% |
| M7: a band invites use as a stop level | R-10 caveat on screen; no entry or exit wording |
| M7: P90 36 h on top of about 5 h a week (A-04) | build in assistant sessions, or slip past 2026-12-31 and apply change control |

## Production checklist
security ◐ (no login by design; R-03 accepted, D-005; publish guard T-212) · tests ✔ · observability ◐ (run log; no alert on a missed day, T-216) · rollback ✔ (redeploy previous) · cost ✔ A-03 · docs ✔
