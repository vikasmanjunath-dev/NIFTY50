# Open tasks, 2026-12-25

Snapshot of [TRACKER.md](../../TRACKER.md#execution-tracker), which stays the source. 130 open: 123 not started, 5 in progress, 2 parked. 218 of 348 done.

## M5 Forward record (2)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-009 | P0 | 0 | 🟦 | Accumulate 60 data dates |
| T-011 | P1 | 3 | ⬜ | Interim then final review against S-1 and K-1 |

## M17 Intraday shakedown (2)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-203 | P0 | 4 | 🟦 | Ten-session forward shakedown with the intraday ledger |
| T-204 | P0 | 3 | 🟦 | Kill-criteria review K-7 and K-8 and a written verdict per KR8.x |

## M18 Reliability (old) (2)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-215 | P1 | 2 | 🟦 | `ops/runlog.py`, `scripts/daily_refresh.py`: seconds per step |
| T-216 | P2 | 1 | ⬜ | `scripts/daily_refresh.py`: macOS notification when a run fails or a weekday has no timely forecast |

## M19 K-2 check (1)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-217 | P0 | 1 | ⬜ | K-2 check on 2027-01-31: `python3 scripts/forward_report.py` |

## M20 Housekeeping (2)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-218 | P2 | 1 | ⬜ | Owner: restore the newest iCloud ledger backup on a second machine |
| T-219 | P3 | 1 | ⬜ | Move `TRACKER.md` Work Log to `docs/reports/`; keep the headers `scripts/build_tracker_xlsx.py` reads |

## M21 Quant: rules and facts (5)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-220 | P0 | 4 | ⬜ | Write `docs/QUANT_RULE.md` (measures, windows, candidates, adoption, K-9); confirm A-20; commit before any … |
| T-221 | P0 | 4 | ⬜ | `features/quant/registry.py`: one spec per §17.3 measure; `pytest -q tests/test_quant_registry.py` |
| T-222 | P0 | 6 | ⬜ | `scripts/audit_quant_inputs.py` → `reports/quant_inputs.json`: EPS vs splits, dividend and index coverage, … |
| T-223 | P0 | 8 | ⬜ | `features/quant/facts.py`, `company.py` price and activity facts + truncation tests |
| T-224 | P1 | 8 | ⬜ | Company facts: trailing sums, split-adjusted EPS, P/E, yield |

## M22 Quant: risk engine (5)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-225 | P0 | 6 | ⬜ | `eval/var_backtest.py`: pinball, Kupiec, Christoffersen, ES ratio, date-block interval |
| T-226 | P0 | 8 | ⬜ | `scripts/run_var_study.py` → `reports/var_study.json` (development and confirm only) |
| T-227 | P1 | 4 | ⬜ | `scripts/run_beta_study.py` → `reports/beta_study.json` |
| T-228 | P0 | 8 | ⬜ | `scripts/run_cov_study.py` → `reports/cov_study.json` |
| T-229 | P0 | 2 | ⬜ | Open holdout once for the winners; verdicts in `docs/AUC_PLAN.md` |

## M23 Quant: daily build (3)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-230 | P0 | 6 | ⬜ | `scripts/build_quant.py` + `daily_refresh.py` step after the forecast |
| T-231 | P0 | 5 | ⬜ | `quant_ledger.jsonl`: record, grade, back up |
| T-232 | P0 | 6 | ⬜ | `ops/quant_api.py` routes, `serve.py --quant`, docs |

## M24 Quant: screens (3)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-233 | P0 | 8 | ⬜ | `web/quant.js`: stock panels |
| T-234 | P0 | 8 | ⬜ | Mix panel: risk share, effective bets, shocks, replays |
| T-235 | P2 | 6 | ⬜ | Compare and screener columns + CSV |

## M25 Quant: proof (3)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-236 | P0 | 6 | ⬜ | `scripts/recompute_quant.py`: independent recompute from raw files |
| T-237 | P0 | 6 | ⬜ | Wording, export-exclusion, keyboard, contrast, speed tests |
| T-238 | P0 | 2 | ⬜ | Owner answers the six questions unaided; record time and misreadings |

## M26 Week 0 rescue (2)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-240 | P0 | 1 | ⬜ | Owner: review and commit the 2026-12-25 planning files, or set them aside, so the publish guard passes |
| T-242 | P1 | 1 | ⬜ | Owner: approve removal of unused indexes (`vector_index_bge-m3`, `vector_index_qwen3-embedding`) and … |

## M27 Reliability and data (7)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-244 | P0 | 3 | 🟦 | Survive sleep (D-029): `caffeinate -is` in `ops/preopen.py`; `docs/OPERATIONS.md` says leave the lid open on … |
| T-248 | P1 | 6 | ⬜ | `ops/runlog.py`: read step seconds over 10 runs; fix the two slowest (cap, cache or parallel) |
| T-249 | P0 | 8 | ⬜ | `data/contracts.py`: columns, ranges, row floor, max age per source; checked after each ingest |
| T-250 | P0 | 6 | ⬜ | `scripts/check_nse_daily.py`: compare the 50 closes with the NSE daily file each evening → … |
| T-251 | P1 | 5 | ⬜ | `ops/anomalies.py`: moves, zero volume, duplicate or missing sessions; count on System |
| T-252 | P1 | 6 | ⬜ | TATAMOTORS to TMPV current symbol, history kept (B-79): `data/instrument_master.py` |
| T-254 | P2 | 1 | ⬜ | Python version check; dependencies are already pinned (19 of 19 in `requirements.txt`) |

## M28 Evidence engine (8)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-255 | P0 | 6 | ⬜ | `eval/promises.py`: one record per claim type (probability, 90% range, next-day band, mix swing) with … |
| T-256 | P0 | 5 | ⬜ | `scripts/kept_promises.py` → `reports/kept_promises.json` with intervals by date blocks |
| T-257 | P1 | 6 | ⬜ | `web/app.js` Model page: scoreboard of claims and state |
| T-258 | P0 | 4 | ⬜ | `docs/EXPERIMENTS.md` register: date, rule hash, data window, trials, verdict; test that each report names … |
| T-259 | P1 | 6 | ⬜ | Snapshot model inputs per forecast date (hash and compact copy) for exact replay |
| T-260 | P2 | 6 | ⬜ | Weekly review page: last week's claims against outcomes |
| T-261 | P0 | 1 | ⬜ | Question diary: owner notes each real question for two weeks in `data/processed/diary.md` |
| T-262 | P0 | 3 | ⬜ | One mix report produced by a throwaway script and read by the owner |

## M29 First verdicts (6)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-263 | P0 | 1 | ⬜ | K-2 written verdict (runs T-217) |
| T-264 | P1 | 1 | ⬜ | K-7 verdict: `reports/intraday_quality.json` |
| T-265 | P1 | 3 | ⬜ | Ten-session shakedown verdict and KR8.x final (T-203, T-204) |
| T-266 | P0 | 4 | ⬜ | S-1 and K-1 verdict with intervals (T-011), and coverage miss R-28 |
| T-267 | P1 | 6 | ⬜ | Range fix study for R-28 under a rule written first: `scripts/run_vol_calibration.py` |
| T-268 | P0 | 3 | ⬜ | Quarterly review: re-baseline PLAN.md, prune BRAINSTORM verdicts |

## M30 Mix workbench (14)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-269 | P0 | 8 | ⬜ | `ops/holdings.py`: import broker holdings CSV (two formats), map symbols, report unreadable lines; stays on … |
| T-270 | P0 | 8 | ⬜ | Mix engine: VaR, ES, risk share, effective bets on the adopted methods: `features/quant/mix.py` |
| T-271 | P0 | 6 | ⬜ | Level calibration multiplier for mix volatility, rule first: `scripts/run_mix_calibration.py` |
| T-272 | P0 | 8 | ⬜ | What-if: add, trim or swap; before and after of each measure |
| T-273 | P1 | 6 | ⬜ | Shocks and replays, user-defined sector shock, with residual band |
| T-274 | P2 | 5 | ⬜ | Calm vs stress correlation and hidden-overlap note |
| T-275 | P1 | 6 | ⬜ | Cost calculator with dated charges table and turnover cost per year. Reuse `features/intraday_costs.charges` |
| T-276 | P2 | 3 | ⬜ | Position size from rupee risk with gap warning |
| T-277 | P0 | 8 | ⬜ | `web/portfolio.js`: workbench page, keyboard and 375 px |
| T-278 | P0 | 6 | ⬜ | "Why did my mix move today": market, sector, own split |
| T-279 | P0 | 6 | ⬜ | Mix forecast ledger: record daily, grade next day, back up |
| T-280 | P1 | 5 | ⬜ | Evening "what changed in your holdings" summary |
| T-281 | P1 | 3 | ⬜ | Local usage count (page opens per day, no content) for K-12 |
| T-347 | P0 | 4 | ⬜ | Shadow mixes: record 100 fixed seeded 10-name mixes beside the owner's in the mix ledger |

## M31 Events and filings (10)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-282 | P0 | 8 | ⬜ | `features/calendar.py`: meetings, results, ex-dates, index changes, known-at time kept |
| T-283 | P1 | 6 | ⬜ | Past move around each event type with n and interval |
| T-284 | P0 | 8 | ⬜ | Calendar page and holdings morning brief |
| T-285 | P2 | 3 | ⬜ | Ex-dividend and split notes on price charts |
| T-286 | P1 | 6 | ⬜ | Filing type tags on stock pages via existing classifier, abstentions shown |
| T-287 | P2 | 4 | ⬜ | "New since last visit" filings for holdings |
| T-288 | P2 | 8 | ⬜ | Flag study: auditor, resignation, pledge, rating filings; precision on a hand-labelled 200 |
| T-289 | P2 | 6 | ⬜ | Owner-set measure thresholds and local notification (no price-move alerts) |
| T-290 | P2 | 1 | ⬜ | Human relevance labels: `scripts/label_cli.py`, `human_agreement.py` |
| T-291 | P2 | 4 | ⬜ | Year-on-year change table per company from stored filings |

## M32 Explain and learn (9)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-292 | P0 | 8 | ⬜ | Definition pop-over per measure: meaning, limit, n, as-of, track record |
| T-293 | P1 | 5 | ⬜ | Guide rewritten around the six questions with the user's own numbers |
| T-294 | P2 | 5 | ⬜ | Printable monthly mix report |
| T-295 | P1 | 8 | ⬜ | Decision journal: append-only entries with an expectation and horizon |
| T-296 | P1 | 6 | ⬜ | Journal grading and the user's own calibration view |
| T-297 | P2 | 8 | ⬜ | Trade book import: turnover, cost share, hold time (reuse `features/journal_pairs.py`) |
| T-298 | P1 | 3 | ⬜ | Data wipe button for holdings, journal and trades |
| T-299 | P0 | 3 | ⬜ | Comprehension test with two other people (six questions) |
| T-300 | P2 | 4 | ⬜ | Glossary and summary view preset for a long-term investor |

## M33 Nifty 500 panels (7)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-301 | P0 | 8 | ⬜ | Quant facts for 500 names from the price-return store, labelled |
| T-302 | P0 | 8 | ⬜ | Loss method tested on 500 by segment under a new rule; small caps may fail |
| T-303 | P1 | 4 | ⬜ | Circuit-limit and illiquidity flags on loss figures |
| T-304 | P1 | 8 | ⬜ | Screener and stock pages for 500 quant panels |
| T-305 | P2 | 4 | ⬜ | "How unusual" move and volume percentiles across 500 |
| T-306 | P1 | 4 | ⬜ | 500 forward grading report and K-5 recheck |
| T-307 | P1 | 4 | ⬜ | Refresh budget with 500 quant step |

## M34 New data spikes (7)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-308 | P1 | 8 | ⬜ | Spike: parse balance sheet from half-yearly XBRL for 10 companies |
| T-309 | P2 | 6 | ⬜ | Spike: share count source and market cap |
| T-310 | P2 | 6 | ⬜ | Spike: shareholding pattern and pledge source; terms read |
| T-311 | P3 | 4 | ⏸ | Spike: insider trade disclosure source |
| T-312 | P1 | 2 | ⬜ | Gate decision per source: build in 2028 or drop |
| T-313 | P2 | 2 | ⬜ | Restatement check run quarterly: `verify_fundamentals.py --restated` |
| T-348 | P2 | 4 | ⬜ | Spike: exchange surveillance lists (ASM, GSM) as a dated flag on 500-name loss figures; read terms first |

## M35 Intraday year-end (7)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-314 | P1 | 8 | ⬜ | Re-run pattern grid on 12 months of Yahoo bars (after 2027-09-21) |
| T-315 | P1 | 5 | ⬜ | Volume clock forward coverage by segment |
| T-316 | P2 | 5 | ⬜ | Range clock re-test unchanged on new data |
| T-317 | P2 | 4 | ⬜ | Wire or delete `ops/intraday_alerts.py`; two triggers read absent columns |
| T-318 | P2 | 2 | ⬜ | Broker feed decision (owner): credential, terms, depth |
| T-319 | P2 | 4 | ⬜ | Intraday storage rotation: 1-minute 90 days, 5-minute 3 years |
| T-320 | P1 | 2 | ⬜ | Keep-or-cut review of intraday pages from usage count |

## M36 Model lifecycle (5)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-321 | P1 | 8 | ⬜ | Shadow challenger recorder beside the frozen model, never shown |
| T-322 | P2 | 8 | ⬜ | Challenger candidates under one rule: refit cadence, implied volatility with a year more data |
| T-323 | P1 | 6 | ⬜ | Drift and calibration monitor for the live model with alert levels. Extend `monitoring/drift.py` |
| T-324 | P3 | 6 | ⏸ | Index-level range forecast study |
| T-325 | P0 | 4 | ⬜ | Annual model review: keep, replace or retire, including the direction pipeline |

## M37 Legal and distribution (7)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-326 | P0 | 3 | ⬜ | Owner: read Yahoo and NSE terms; record what is permitted |
| T-327 | P1 | 2 | ⬜ | Owner: written view from a qualified adviser on risk metrics shown to others |
| T-328 | P1 | 8 | ⬜ | Fresh install in ≤30 min on another Mac; first-run data setup script |
| T-329 | P1 | 2 | ⬜ | Restore drill on a second machine (T-218), then quarterly |
| T-330 | P2 | 4 | ⬜ | Encrypted off-machine ledger copy |
| T-331 | P1 | 2 | ⬜ | Public copy decision for 2028: keep, shrink or remove |
| T-332 | P3 | 8 | ⬜ | Packaging spike for a second user, local only |

## M38 Year close (3)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-343 | P0 | 4 | ⬜ | Annual verdict on every KR and K rule |
| T-344 | P1 | 4 | ⬜ | Re-run the brainstorm; score 2027 verdicts against what happened |
| T-345 | P0 | 6 | ⬜ | 2028 plan |

## M39 Upkeep and red team (10)
| Task | Pri | h | State | What |
|---|---|---|---|---|
| T-333 | P3 | 2 | ⬜ | Move tracker history to `docs/reports/` (runs T-219) |
| T-334 | P2 | 8 | ⬜ | Split `ops/web.py` by page group |
| T-335 | P3 | 8 | ⬜ | Split `web/app.js` page modules further |
| T-336 | P3 | 6 | ⬜ | Group `scripts/` into daily, study, one-off; update launchd paths and docs |
| T-337 | P2 | 8 | ⬜ | Browser smoke test of main pages |
| T-338 | P3 | 3 | ⬜ | Coverage report for `ops/`, `features/quant/`, `data/` |
| T-339 | P1 | 6 | ⬜ | Red-team week Q2: try to make the app state something false |
| T-340 | P1 | 6 | ⬜ | Red-team week Q3 |
| T-341 | P1 | 6 | ⬜ | Red-team week Q4 |
| T-342 | P2 | 4 | ⬜ | Dependency and security update pass, mid-year |

## Outside the tracker
| List | Open | Note |
|---|---|---|
| [INTRADAY_AUDIT.md](../INTRADAY_AUDIT.md) | 90 of 119 | 29 fixed in commits; uncommitted scanner and alert edits are not yet matched to IDs |
| [AUDIT_TASKS](AUDIT_TASKS_2026-12-25.md) | 66 of 66 | no results filled |
