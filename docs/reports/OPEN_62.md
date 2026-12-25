# The 62 open non-feature tasks (2026-12-25)

The owner approved all of them in chat. A task is ticked only when its check passes for real. States copied from TRACKER.md on 2026-12-26.

## A: data-source spikes
Who: agent

| # | Task | What | State |
|---|---|---|---|
| 1 | T-308 | Spike: parse balance sheet from half-yearly XBRL for 10 companies | done |
| 2 | T-309 | Spike: share count source and market cap | done |
| 3 | T-310 | Spike: shareholding pattern and pledge source; terms read | done |
| 4 | T-311 | Spike: insider trade disclosure source | done |
| 5 | T-312 | Gate decision per source: build in 2028 or drop | done |
| 6 | T-348 | Spike: exchange surveillance lists (ASM, GSM) as a dated flag on 500-name loss figures; read terms first | done |

## B: studies on stored data
Who: agent; human labels in 288/290 cannot be done by me

| # | Task | What | State |
|---|---|---|---|
| 7 | T-288 | Flag study: auditor, resignation, pledge, rating filings; precision on a hand-labelled 200 | doing |
| 8 | T-290 | Human relevance labels: `scripts/oneoff/label_cli.py`, `scripts/oneoff/human_agreement.py` | doing |
| 9 | T-306 | 500 forward grading report and K-5 recheck | doing |
| 10 | T-313 | Restatement check run quarterly: `scripts/oneoff/verify_fundamentals.py --restated` | done |
| 11 | T-324 | Index-level range forecast study | done |

## C: intraday and operations
Who: agent / lead

| # | Task | What | State |
|---|---|---|---|
| 12 | T-215 | `ops/runlog.py`, `scripts/daily_refresh.py`: seconds per step | doing |
| 13 | T-248 | `ops/runlog.py`: read step seconds over 10 runs; fix the two slowest (cap, cache or parallel) | doing |
| 14 | T-307 | Refresh budget with 500 quant step | doing |
| 15 | T-317 | Wire or delete `ops/intraday_alerts.py`; two triggers read absent columns | done |
| 16 | T-319 | Intraday storage rotation: 1-minute 90 days, 5-minute 3 years | done |
| 17 | T-242 | Owner: approve removal of unused indexes (`vector_index_bge-m3`, `vector_index_qwen3-embedding`) and `_pattern_research_cache` | done |
| 18 | T-240 | Owner: review and commit the 2026-12-25 planning files, or set them aside, so the publish guard passes | done |
| 19 | T-350 | Owner: replace the 2025-03-18 placeholder bars with the NSE file (B-104)? It changes inputs of the frozen model during its forward test | done |

## D: tests and quality
Who: agent; 340 and 341 are Q3/Q4 weeks, run early and labelled so

| # | Task | What | State |
|---|---|---|---|
| 20 | T-337 | Browser smoke test of main pages | done |
| 21 | T-338 | Coverage report for `ops/`, `features/quant/`, `data/` | done |
| 22 | T-339 | Red-team week Q2: try to make the app state something false | done |
| 23 | T-340 | Red-team week Q3 | done |
| 24 | T-341 | Red-team week Q4 | done |
| 25 | T-342 | Dependency and security update pass, mid-year | doing |

## E: written decisions and docs
Who: agent; owner approvals recorded as given in chat

| # | Task | What | State |
|---|---|---|---|
| 26 | T-264 | K-7 verdict: `reports/intraday_quality.json` | done |
| 27 | T-268 | Quarterly review: re-baseline PLAN.md, prune BRAINSTORM verdicts | open |
| 28 | T-293 | Guide rewritten around the six questions with the user's own numbers | doing |
| 29 | T-318 | Broker feed decision (owner): credential, terms, depth | done |
| 30 | T-320 | Keep-or-cut review of intraday pages from usage count | done |
| 31 | T-326 | Owner: read Yahoo and NSE terms; record what is permitted | doing |
| 32 | T-331 | Public copy decision for 2028: keep, shrink or remove | doing |
| 33 | T-332 | Packaging spike for a second user, local only | done |

## F: code reorganisation (last, touches everything)
Who: one agent after all others are merged

| # | Task | What | State |
|---|---|---|---|
| 34 | T-219 | Move `TRACKER.md` Work Log to `docs/reports/`; keep the headers `scripts/build_tracker_xlsx.py` reads | done |
| 35 | T-333 | Move tracker history to `docs/reports/` (runs T-219) | done |
| 36 | T-334 | Split `ops/web.py` by page group | done |
| 37 | T-335 | Split `web/app.js` page modules further | done |
| 38 | T-336 | Group `scripts/` into daily, study, one-off; update launchd paths and docs | done |

## G: waits for dates or data
Who: prepare scripts only; no verdict before its date

| # | Task | What | State |
|---|---|---|---|
| 39 | T-009 | Accumulate 60 data dates | doing |
| 40 | T-011 | Interim then final review against S-1 and K-1 | open |
| 41 | T-203 | Ten-session forward shakedown with the intraday ledger | doing |
| 42 | T-204 | Kill-criteria review K-7 and K-8 and a written verdict per KR8.x | doing |
| 43 | T-217 | K-2 check on 2027-01-31: `python3 scripts/forward_report.py` | open |
| 44 | T-263 | K-2 written verdict (runs T-217) | open |
| 45 | T-265 | Ten-session shakedown verdict and KR8.x final (T-203, T-204) | open |
| 46 | T-266 | S-1 and K-1 verdict with intervals (T-011), and coverage miss R-28 | open |
| 47 | T-267 | Range fix study for R-28 under a rule written first: `scripts/study/run_vol_calibration.py` | open |
| 48 | T-314 | Re-run pattern grid on 12 months of Yahoo bars (after 2027-09-21) | open |
| 49 | T-315 | Volume clock forward coverage by segment | open |
| 50 | T-316 | Range clock re-test unchanged on new data | open |
| 51 | T-322 | Challenger candidates under one rule: refit cadence, implied volatility with a year more data | open |
| 52 | T-325 | Annual model review: keep, replace or retire, including the direction pipeline | open |
| 53 | T-343 | Annual verdict on every KR and K rule | open |
| 54 | T-344 | Re-run the brainstorm; score 2027 verdicts against what happened | open |
| 55 | T-345 | 2028 plan | open |

## H: needs a person or a second machine
Who: prepare the material; you or others do the rest

| # | Task | What | State |
|---|---|---|---|
| 56 | T-218 | Owner: restore the newest iCloud ledger backup on a second machine | open |
| 57 | T-238 | Owner answers the six questions unaided; record time and misreadings | open |
| 58 | T-261 | Question diary: owner notes each real question for two weeks in `data/processed/diary.md` | open |
| 59 | T-262 | One mix report produced by a throwaway script and read by the owner | open |
| 60 | T-299 | Comprehension test with two other people (six questions) | open |
| 61 | T-327 | Owner: written view from a qualified adviser on risk metrics shown to others | open |
| 62 | T-329 | Restore drill on a second machine (T-218), then quarterly | open |
