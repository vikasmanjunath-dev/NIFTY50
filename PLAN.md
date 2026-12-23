# Plan (order and timing)
Goals: [goals.md](goals.md). Design, risks, decisions: [blueprint.md](blueprint.md). Task state: [TRACKER.md](TRACKER.md#execution-tracker). History: [docs/PLAN.md](docs/PLAN.md).

## Milestones
Done: M0 foundation, M1 walking skeleton, M2 MVP (forecaster, web app, snapshot).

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

## Dates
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
