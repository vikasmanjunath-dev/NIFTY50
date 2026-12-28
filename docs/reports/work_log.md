# Work log (moved from TRACKER.md)

Dated session history and the old hardening backlog. Current tasks: [TRACKER.md](../../TRACKER.md).

### 2026-09-18 → 2026-09-19 — Session 2: Phase 1 build, complete
Full walkthrough, in the order it actually happened:

1. **Setup**: initialized git repo; created the `nifty_analyser/` package skeleton (`data/`, `features/`, `labels/`, `validation/`, `models/`, `eval/`) plus `tests/`, `scripts/`, `data/{raw,processed}/`, `reports/`; added `.gitignore`. Confirmed pandas, numpy, scikit-learn, lightgbm, xgboost, yfinance, pydantic all pre-installed; installed `pyarrow` and `pytest` (missing). Verified live yfinance access with a real pull before writing any ingestion code.
2. **Week 1**: built the point-in-time data contract (`data/schemas.py`, Pydantic, frozen + self-validating — rejects `available_time < event_time`, rejects FAIL-quality records with no reason, rejects internally-inconsistent OHLC), the Nifty 50 instrument master (`data/instrument_master.py`, 50 symbols + sector tags + Yahoo ticker mapping), and IST/point-in-time timestamp helpers (`data/timestamps.py`). 19 tests written and passing before moving on.
3. **Week 2**: built the yfinance ingestion adapter (`data/ingest.py`) with retry/backoff, row-level quality tagging (PASS/WARN/FAIL with a reason), and Parquet caching. Wrote 6 synthetic-data tests first (no network dependency), then ran a real 5-stock pull to prove the adapter end-to-end, then ingested the **full 50-stock universe**. Result: **48/50 succeeded**; `TATAMOTORS.NS` and `LTIM.NS` both 404'd. Investigated rather than ignored: confirmed Tata Motors underwent a real demerger (`TMPV.NS` now trades separately) — a live, unplanned encounter with exactly the "corporate actions / instrument identifiers" pitfall the blueprint's §13 warns about. Documented honestly in code comments and Known Simplifications rather than silently patched over; universe proceeds as 48/50.
4. **Week 3**: built the point-in-time feature store (`data/store.py`): `as_of()`, `latest_as_of()`, and a hard-fail `assert_no_lookahead()` guard. 6 unit tests, then a real-data smoke test proving a same-day bar is genuinely invisible before 15:30 IST and visible after, across all 59,555 real cached rows.
5. **Week 4**: built price/volume features (`features/price_volume.py`), technical indicators (`features/technical.py` — SMA/EMA/MACD/RSI/stochastic/ROC/Bollinger/OBV, hand-implemented rather than via a library so every formula is auditable), the feature-matrix assembler (`features/build.py`), and label engineering (`labels/targets.py` — forward return, ternary direction, and full triple-barrier labelling, each carrying an `outcome_available_time` for later purging). The load-bearing test here is `test_no_lookahead_in_feature_matrix`: build the full 300-bar feature matrix, then rebuild it after chopping off the last 30 bars, and assert every overlapping row is bit-for-bit identical — a direct, mechanical proof that no feature secretly peeks forward, not just an assertion that it shouldn't. 14 more tests total for this week; then a real-data run across the full 48-instrument universe (59,555→68-column feature+label matrix) with NaN patterns checked against theoretical expectation.
6. **Week 5**: built the purged/embargoed walk-forward splitter (`validation/walk_forward.py`), with a companion `assert_folds_are_leakage_free()` guard proven by a test that deliberately smuggles a validation row into a training set and confirms it's caught; two baseline models (`models/baseline.py` — Elastic-Net logistic regression, LightGBM, both fixed-hyperparameter by design); and a metrics dashboard (`eval/metrics.py` — accuracy, balanced accuracy, log loss, Brier, ROC-AUC, Spearman IC). Hit and fixed a real environment issue along the way: a `pip install --force-reinstall scipy` pulled scipy 1.17 (needs numpy ≥2.0) against the pinned numpy 1.26.4, which transitively broke `sklearn` — pinned `scipy==1.13.1` and also removed the `scipy.stats` dependency from the metrics module entirely (Spearman IC is 4 lines via `pandas.rank()`), so the fix is both applied and hardened. Full 57-test suite re-verified green.
7. **End-to-end run**: `scripts/run_phase1_baseline.py` — ingest (cached) → 56 features → 5-day-horizon binary direction label → 5 purged/embargoed walk-forward folds → Logistic + LightGBM per fold → locked report written to `reports/phase1_baseline_metrics.{md,json}`. Result reported honestly in the checklist above: near-zero Information Coefficient, near-coin-flip accuracy — the expected, correct signature of an untuned, technicals-only baseline with no calibration or regime-awareness, per the blueprint's own §1.8 realistic-expectations framing. This is the intended Phase 1 outcome, not a failure.

**Net result**: Phase 1 (weeks 1–5) is fully implemented, tested (57/57 passing), run end-to-end on real 48-stock Nifty data, and its honest (unimpressive, as expected) baseline metrics are locked on disk before any tuning is allowed to touch them — in keeping with §3.1's warning about selection-adjusted statistics.

### 2026-09-19 — Session 3: close the Phase-1 delivery-data gap, then start Phase 2
User asked to complete the one remaining Phase-1 gap and move on. In order:

1. **Investigated the real NSE Bhavcopy/UDiFF endpoints** rather than assuming they weren't reachable. Found the main UDiFF Common Bhavcopy file (`BhavCopy_NSE_CM_...csv.zip`) covers all instrument types but has *no* delivery field; found the actual source for delivery data is a separate NSE report, `sec_bhavdata_full_DDMMYYYY.csv`, which covers the *whole exchange* in one file per day (one HTTP request/day, not one per symbol — far cheaper than the yfinance per-symbol approach).
2. Built `data/bhavcopy.py` and 7 synthetic-data tests, then ran a real smoke test across a trading day, a Sunday, and (deliberately) a date one day off to probe edge behaviour.
3. **Found a real, serious bug this way**: requesting the Sunday-dated URL returned HTTP 200 with Friday's data unchanged, not a 404. Silently accepting this would have mislabelled Friday's delivery data as Sunday's — a genuine point-in-time corruption bug, not a hypothetical one. Fixed by validating the file's own embedded `DATE1` column against the requested date on every fetch (`StaleReportError`), with a regression test that reproduces the exact scenario via a mocked response.
4. Backfilled the full history (1241 trading dates from the existing OHLCV universe, so only genuine trading days were requested): hit and fixed a second bug immediately — the stale-date check itself was comparing a tz-aware timestamp to a tz-naive one and always failing, caught within seconds by watching the live log output rather than trusting a silent background run. Fixed, re-verified against live data, then re-ran the ~9-minute backfill in the background while continuing other work. Result: **1234/1241 dates, 60,733 rows, 100% PASS.**
5. **The 7 "missing" dates are themselves informative**: cross-checking them revealed NSE's own delivery report confirms several dates our yfinance-sourced OHLCV had treated as ordinary trading days (e.g. 2026-09-14) were not trading days at all — directly corroborating a separate degenerate-bar bug found next.
6. While the backfill ran, built the Phase-2 technical indicator expansion (Aroon, CCI, Williams %R, TSI, Keltner, Donchian, CMF, A/D line — 9 tests, including no-lookahead proofs for the two rolling-apply-based indicators) and, on inspecting real output, **found the second bug**: a handful of degenerate (flat OHLC, zero-volume) bars in the yfinance data were only WARN-flagged, silently NaNing out entire 20-day rolling windows (confirmed empirically that `pandas.rolling().sum()` propagates NaN across the whole window rather than skipping it) — corrupting CMF for the following ~20 rows after every such bar. Fixed by making this pattern a FAIL, re-ingested the full universe (58,924 rows vs. 59,265 before — the difference is exactly the newly-caught bad bars), and re-ran the Phase-1 locked baseline script on the corrected data: the near-zero-edge finding held, confirming Phase 1's original conclusion wasn't an artifact of the dirtier data.
7. Ingested the real Nifty 50 index (`^NSEI`) and built cross-sectional features (`features/cross_sectional.py`): relative strength vs. the index, sector-relative return (same-universe equal-weighted proxy, documented as such), rolling beta/correlation, and same-day percentile ranks — 5 tests, including a beta-of-a-clone-to-itself-equals-1 numerical sanity check.
8. Built the macro layer (`data/macro.py` + `features/macro_features.py`) for India VIX, USD-INR and Brent crude — deliberately a *separate* pipeline from the equity adapter, because the equity-specific zero-volume FAIL rule from step 6 would misfire on these series' normal zero-volume state. 11 tests, then real ingestion (1,229 / 1,300 / 1,258 rows respectively, 100% PASS).
9. **Final integration test**: loaded all four data sources (bars, delivery, index, macro) for real, built the full combined feature matrix (98 engineered columns across 59,213 rows), and ran `assert_no_lookahead()` on the fully merged frame at a real historical decision time — passed, proving the point-in-time discipline survives a genuine multi-source merge, not just each source in isolation.

**Net result**: the one open Phase-1 item is closed (with two real bugs found and fixed along the way — both are exactly the categories of failure the blueprint's §13/pitfalls sections warn about, encountered in practice rather than in theory). Phase 2 is underway: 3 of 10 items done (technical expansion, cross-sectional, macro layer), 96/96 tests passing, full suite re-verified after every change.

### 2026-09-19 (continued) — Session 3 part 2: finish the Phase-2 model/validation layer
User asked to keep going into calibration, the regime engine, cost modelling and the ensemble. In order:

1. **Extended the walk-forward validator** (`validation/walk_forward.py`) with `carve_calibration_slice()`: splits a fold's training window into a chronologically-later "calibration" sub-slice and an earlier "fit" sub-slice, applying the identical purge+embargo rule already used for the main train/validation boundary — so a calibrator or meta-model can be fit on genuinely out-of-fold predictions without ever touching the data the base models trained on (Blueprint §3.6's explicit requirement). Added `assert_calibration_slice_leakage_free()` as the matching guard, proven by a deliberate-leak test mirroring the main fold guard. 5 new tests.
2. **Installed CatBoost** as the third champion/challenger candidate (alongside the existing Logistic and LightGBM), verified it handles NaN features natively like LightGBM, and confirmed it doesn't disturb the numpy/scipy/sklearn versions pinned earlier this session.
3. **Built probability calibration** (`models/calibration.py`): sigmoid (Platt) and isotonic, Expected Calibration Error, a reliability table. 7 tests, all fitting/evaluating on properly separated calibration-vs-validation data.
4. **Built selective prediction** (`models/selective.py`): a confidence signal, an abstain mask, a coverage/accuracy sweep, and a target-coverage threshold finder. 9 tests (2 initial test-design mistakes on my own part — an over-tight confidence-threshold boundary and a wrong expectation about what `target_coverage=1.0` should return exactly — caught immediately by the failing tests and fixed by correcting the test expectations, not the code, since the code's behaviour was in fact correct).
5. **Built the regime engine** (`features/regime.py`): rule-based trend (index vs. 50/200-day MAs) and volatility (VIX rolling percentile terciles) regimes, broadcast-merged with the same max-of-both-availability-times rule as the delivery/macro layers. 7 tests including a no-lookahead proof.
6. **Built the cost/slippage model** (`eval/costs.py`): turnover-proportional blended cost, a 1x/2x/5x stress table, Sharpe/return/max-drawdown. 12 tests, including a test that stressing cost must never spuriously *improve* Sharpe.
7. **Built the ensemble** (`models/ensemble.py`): applied `carve_calibration_slice()` *recursively* — once to split a fold's train into (fit, calib), then again to split calib into (meta_fit, calibration) — giving three mutually-separated slices: base models train on `fit`, a Logistic meta-model blends their out-of-fold predictions on `meta_fit`, and the calibrator is fit on the meta-model's out-of-fold output on `calibration`. 4 tests, including a full mutual-leakage-freedom proof across all three slices and a sanity check that the whole stack actually learns a genuinely-learnable synthetic signal (catches a silently-broken pipeline that would otherwise just predict noise).
8. **Wired everything into `scripts/run_phase2_pipeline.py`** and ran it for real on the full 48-instrument, 98-feature dataset (4 walk-forward folds, since each fold now also carves calibration/meta sub-slices out of its training window).
9. **Found and fixed a third real bug by reading the actual output, not just the pass/fail of tests**: two folds showed nonsensical log loss (1.87 and 3.52 — worse than a naive coin-flip's 0.693). Rather than accept or hand-wave this, traced it directly: pulled that fold's calibrated probabilities, found 703/8868 were exactly 1.0, checked how many of those were wrong (303), and confirmed the mechanism (isotonic regression's tail "shelf" from a one-class-only calibration region). Fixed in `Calibrator.apply()` by clipping to [0.01, 0.99], added two regression tests reproducing the exact pathology (one checking the clip directly, one checking log loss stays bounded even in the worst case), then re-ran the full pipeline: log loss across all 4 folds dropped into a sane 0.70–1.00 range with no other metric moving materially, confirming the fix was precise.
10. **Built feature drift monitoring** (`monitoring/drift.py`): Population Stability Index with industry-standard thresholds, plus a data-freshness staleness check. 10 tests, then a real-data run comparing an early vs. a recent 90-day window — correctly flagged USD-INR/VIX/Brent (genuine multi-year macro shifts) and level-based technicals (SMA/EMA/OBV) as drifted, while return-based features stayed stable.

**Net result**: 9 of Phase 2's 10 items are done (only fundamentals ingestion, and FII/DII flow data specifically within the macro item, remain unstarted — both blocked on not yet having identified a reliable free data source, not on remaining effort). 151/151 tests passing. Three real bugs found and fixed across this session's two parts, all documented with their exact mechanism and fix rather than glossed over. The locked Phase 2 report (`reports/phase2_enriched_metrics.md`) shows the enriched, calibrated, ensembled, cost-aware pipeline still finds no robust edge — precisely the honest, expected outcome at this stage, now demonstrated with materially more rigour than Phase 1.

### 2026-09-19 (continued) — Session 3 part 3: close the last Phase-2 gap — fundamentals
User asked to find a real fundamentals data source and close this out properly, the same way the delivery-data gap was closed. In order:

1. **Ruled out yfinance first, by testing it directly** rather than assuming: `Ticker.info` gives only a current snapshot (no history at all -- useless for backtesting), and `quarterly_income_stmt`/`quarterly_balance_sheet` give only 3-5 quarters of history for an Indian large-cap. Nowhere near enough for a 5-year backtest.
2. **Found NSE's own `corporates-financial-results` API** (same family of official endpoint as the delivery-data source), which lists every quarterly filing with an exact `broadCastDate` timestamp and a link to the filing's raw XBRL.
3. **Investigated the XBRL structure before writing any extraction code**, because a first look revealed genuine ambiguity: the same tag appeared under two different `contextRef`s with *identical* period dates but very different values (e.g. Reliance Q3-FY25 revenue: 1.28 lakh cr vs. 3.97 lakh cr, same quarter). Resolved this empirically rather than guessing: pulled Reliance's separately-filed *Consolidated* result for the same quarter (revenue 2.44 lakh cr, EPS 13.70) and cross-checked it against independently-plausible, real-world-known magnitudes and against yfinance's own EPS series for adjacent quarters -- confirmed the smaller-magnitude context value is reliably the single-quarter figure. Independently re-confirmed against TCS (a structurally very different business) before trusting the heuristic at all.
4. Built `data/fundamentals.py` (extraction, with the cross-validation safety net built in from the start, not bolted on after) and `features/fundamentals.py` (an as-of carry-forward point-in-time merge, using `pandas.merge_asof(direction="backward")`, which cannot look forward by construction). 19 tests, including a direct proof that the merge never uses a not-yet-published quarter.
5. **First full-universe backfill run surfaced three real, systematic problems**, not edge cases -- caught by reading the actual output instead of just the exit code:
   - `NSE:M&M` returned zero filings. Traced to the raw `&` breaking the API query string. Fixed with URL-encoding.
   - **Every single banking stock failed 100%** (ICICIBANK, SBIN, KOTAKBANK, AXISBANK, INDUSINDBK) -- a systematic pattern, not noise. Investigated one bank's real filing directly and found banks file under different tag names in the same taxonomy (`InterestEarned` instead of `RevenueFromOperations`, `ProfitLossForThePeriod` instead of `ProfitLossForPeriod`, etc.). Added as fallback candidate tags, tried in priority order.
   - The cross-validation safety net itself had a bug: it could match a date in yfinance's data whose *value* was NaN, then silently compare our number against that NaN and report a false "MISMATCH" instead of "nothing to compare". Fixed with an explicit NaN check, with a regression test reproducing the exact scenario.
6. **Re-ran the full backfill after all three fixes**: 46/48 instruments, 1128 filings, 99.6% PASS (1123/4/1). Only the two insurance companies (SBILIFE, HDFCLIFE) remain uncovered -- a third, IRDAI-regulated disclosure pathway, flagged explicitly rather than silently missing.
7. **Investigated the one remaining real EPS mismatch instead of dismissing it as noise**: Nestlé India showed ours=7.14 vs. yfinance=3.57, exactly 2x. Checked `yfinance`'s own split history and found a 2:1 split on 2025-08-08 -- *after* the Dec-2024 filing but before "now". yfinance retroactively restates historical EPS for splits; our figure is the genuine as-filed, point-in-time-correct value. Documented as a validation of the approach, not a defect.
8. **Final integration**: merged fundamentals into the full existing 98-column feature matrix (price/technical + delivery + cross-sectional + macro), producing a 116-column combined matrix at 94.5% fundamentals coverage, with `assert_no_lookahead()` passing on the complete frame -- the same standard applied to every other data layer this session.

**Net result**: Phase 2 is now genuinely 10/10. 171/171 tests passing. Three more real bugs found and fixed (six total across this session, all documented with exact mechanism rather than glossed over). Also noticed and flagged, unprompted, a stray `python -m pip --version` line that appeared at the top of this file outside of any edit made here -- left in place for the user to confirm rather than silently removed.

### 2026-09-20 — Session 4: Phase 3 — RAG + LLM intelligence layer, start to finish
User asked to remove the stray line (done first) and start Phase 3. Built the entire Part 4 architecture in one session, including two significant mid-flight redesigns driven by real data rather than assumptions holding up. In order:

1. **Checked the environment honestly before choosing an approach**: no `sentence-transformers`, `rank_bm25`, or `faiss` installed. Rather than installing heavy new ML dependencies (real risk, after two scipy/numpy ABI incidents already this session), checked for a local Ollama server first -- found one already running with `mxbai-embed-large` (a real 1024-dim embedding model) and several LLMs (`llama3.2:3b`, `qwen2.5:3b`, others) already pulled. Verified both the embedding and generation endpoints directly before committing to this as the design, and hand-implemented BM25 (auditable, no new dependency, same style as the technical indicators in Part 2).
2. **Found NSE's `corporate-announcements` API** and confirmed real, current data (through "today", unlike fundamentals' ~Dec-2024 ceiling) with an exact, to-the-second exchange-dissemination timestamp -- the most precise point-in-time field of any source in this project.
3. Built the document schema, ingestion, chunking, embeddings, hybrid retrieval (BM25 + dense + RRF) with a point-in-time firewall, evidence packs, structured event extraction, RAG->ML fusion, the LLM explanation layer, and hallucination guardrails -- each with its own test suite before moving to the next, mirroring the discipline established in Phases 1-2. 8 new modules, ~120 new tests, all passing before any real backfill was attempted.
4. **First backfill attempt was a real, measured mistake, not a hypothetical one**: one HTTP request per (symbol, ~45-day window) -- ~1,900 requests. Killed it after 13 minutes once the user asked "is there a faster alternative" prompted investigating properly rather than just waiting: found NSE's *whole-exchange* announcements endpoint (omit the symbol filter), confirmed byte-for-byte identical results to the per-symbol query when filtered client-side, and confirmed it honours date windows up to 365 days with no truncation. Rebuilt the ingestion module around it and re-ran: **13 requests, under 4 minutes, 43,623 announcements, 48/48 instruments, 100% PASS, full 2021-2026 coverage**.
5. **Inspecting the real, full category vocabulary (171 unique strings) exposed a real design flaw**: the materiality classifier, built from one company's narrow sample, exact-matched a curated category set that badly under-covered the real taxonomy's case variants, pluralisation and granular sub-types. Rewrote as keyword-based matching and re-verified against the real data (67%/22%/11% Low/Medium/High, with sensible categories populating High) before trusting it.
6. **Ran the full RAG+LLM+guardrail pipeline end-to-end against the real local model** (not mocked) across 5 different instruments, and found two more real bugs by reading actual model output rather than just checking pass/fail: (a) the LLM's numbered-list formatting ("1. ... 2. ...") got flagged by the numeric guardrail as invented figures -- fixed by excluding bare 1-2 digit integers, an explicit documented trade-off; (b) a response correctly quoting "2024" from an evidence item's `publication_time` (shown to the LLM in the prompt) got flagged because the guardrail only checked the separate `claim_span` field -- fixed by making the guardrail's evidence definition exactly match what the model was actually shown. Re-ran after both fixes: 5/5 real examples pass every guardrail (previously 4/5).
7. **A second real scaling problem was caught by watching a run stall, not by assuming it would work**: the retrieval-evaluation script initially passed the *full* 43,623-document corpus to `hybrid_retrieve` for each of 30 test queries, which embeds its entire eligible candidate pool per call -- for a query late in the 5-year history, that meant tens of thousands of fresh Ollama embedding calls before scoring could even begin. Killed after ~2 minutes of near-zero progress (checked elapsed time and embedding-cache growth rather than waiting indefinitely), and fixed by building a fixed, pre-embedded, stratified 600-document evaluation pool once up front -- standard practice for retrieval evaluation, and a real, flagged architecture limitation of `hybrid_retrieve` itself for future large-corpus use (not silently patched over as if it weren't a real gap).
8. **Ran the actual retrieval evaluation and the full RAG+LLM example set on the corrected pipeline**: MRR 0.886 (the correct company's document is almost always ranked first), Recall@10 0.184 (expected and explained, not a red flag, given the bounded pool's relevant-document counts).
9. **Ran the ablation test that the whole Part 4 build exists to enable** (Blueprint §4.10/§28's central question: does this add incremental trading value?): a paired comparison of the Phase 2 LightGBM model with vs. without the new RAG event features, on identical walk-forward folds. Result, reported exactly as found: **no meaningful IC improvement (mean diff -0.011, negative in all 4 folds)**. Per the blueprint's own operating rule, these features are kept in the explanation/research layer and are explicitly *not* promoted into the live trading signal on this evidence -- the correct, disciplined outcome, not a failure of the build.

**Net result**: Phase 3 is 9/9. 279/279 tests passing. Five more real bugs/design corrections found and fixed this session (eleven total across the four sessions so far), two of them caught specifically by watching real runs behave badly rather than trusting a design on paper. A real, local, working RAG+LLM+guardrails pipeline exists and is verified end-to-end against actual local infrastructure, not mocked -- and it honestly reports that its own event features don't yet move the needle on trading performance, exactly the discipline the blueprint's Part 4 is built around.

### 2026-11-24 — Session 7: repo-state discovery, base-layer rebuild, survivorship-bias-free universe

1. **Found the project folder had been reduced** (files last modified 2026-09-23 22:41; `.git` holds a single "Add Readme" commit, everything else untracked): only Phase 3 (`documents/`), `features/{events,fundamentals}.py`, `data/fundamentals.py`, their tests and the three Phase-3/backfill scripts survived. The base layer (schemas, config, timestamps, instrument master, ingestion, store, price/technical features, labels, walk-forward, models, metrics) and the Phase 1/2 modules/pipelines described elsewhere in this tracker (delivery, macro, FII/DII, insurance fundamentals, cross-sectional, regime, calibration, ensemble, costs, drift, `run_phase1/2` scripts, `build_tracker_xlsx.py`) are **not on disk** and were not recoverable from the machine. Their historical entries above remain as the record of what was built and verified at the time; they are not currently runnable. No git commands were run beyond read-only `log`/`status`, per instruction.
2. **Rebuilt the base layer against the surviving code's contracts** (the 151 surviving tests were the specification — all passed against the rebuilt layer): `config`, `data/{schemas,timestamps,instrument_master,ingest,store}`, `features/{price_volume,technical,build}` (59 hand-implemented, backward-looking features), `labels/targets`, `validation/walk_forward` (purged + embargoed, expanding), `models/baseline` (fixed hyperparameters, no tuning), `eval/metrics`. Added `tests/test_core_layer.py` (16 tests) including the truncate-the-future feature proof, a per-instrument no-cross-contamination proof, and a leakage guard shown to catch a deliberately smuggled validation row. One real bug caught by those tests: `np.datetime64` comparisons on tz-aware columns in the first walk-forward draft (3 failing tests) — fixed with pandas-native comparisons.
3. **Instrument master fixed at the source**: the old "current" list had been found stale (UPL *and* Shriram Finance both listed, though they were a 1-for-1 swap on 2024-03-28; ONGC missing; six recent constituents absent). The rebuilt master is the correct current 50 + 10 leavers. Live-probed tickers: Tata Motors → `TMPV.NS`, LTIMindtree → `LTM.NS` (both full history from 2021) — **closing the old 48/50 gap**; `HDFC.NS` returns nothing at all.
4. **Ingested 59 instruments + the Nifty index** (2021-01-01 → 2026-11-23, quality-tagged PASS/WARN/FAIL; FAIL = Yahoo's flat-OHLC zero-volume placeholder bars, excluded).
5. **Survivorship-bias comparison, run on real data** (same 59 features, labels, 4 identical purged/embargoed date folds, LightGBM + Elastic-Net logistic; biased = today's 50 projected backward; PIT = real membership; 63,054 vs 63,083 rows):
   - Phantom rows (a stock before it joined the index, present only in the biased universe): 5,756 rows / 9 names, annualised 1-day-forward return **+32.4%**. Omitted rows (real members that later left): 5,785 rows / 9 names, **+3.4%**.
   - Equal-weight universe: biased **+11.8%/yr (Sharpe 0.82)** vs PIT **+9.2%/yr (Sharpe 0.65)** → **survivorship premium +2.6%/yr, t = 3.13**. The bias is real, statistically significant, and comes from exactly the mechanism §3.4 describes: stocks enter the biased universe *before* their promotion-driving run-ups.
   - Model skill: **no edge in either universe** — mean accuracy 50.3–51.1%, ROC-AUC 0.507–0.510, pooled IC +0.011 to +0.018, cross-sectional IC +0.004 to +0.022; biased and PIT are statistically indistinguishable. Honest reading: with a technical-only feature set there was no edge for the bias to inflate, so correcting it changes *backtested index-level returns*, not model skill.
6. **Rebuilt the lost Phase 2 layers** (see the "Phase 2 REBUILT" checklist block): macro, regime, cross-sectional, delivery, fundamentals (general + insurance), FII/DII, calibration, selective prediction, ensemble, costs, drift, the Phase 2 pipeline and the fundamentals/FII-DII ablation. ~110 new tests (suite: 211 passing). Real bugs found by running against live data, each fixed at the source with a regression test: (a) NSE served an **.xlsx under the .csv URL** for 2022-08-08, which crashed the delivery backfill (and would otherwise have silently dropped a real trading day); (b) the surviving `features/fundamentals.py` lacked the **zero-denominator guard** on YoY growth, so 256 EPS-growth and 68 revenue-growth values were `inf` and crashed the linear model's imputer — the same bug fixed in an earlier session and lost with the reduced repo; the pipeline now asserts no infinities in any feature column; (c) LTIMindtree/Tata Motors had **changed NSE symbols** (`LTM`/`TMPV`), silently yielding zero announcements and fundamentals for both until aliases were added. Process note: two of my own background "wait" loops used `pgrep -f` on a pattern contained in their own command line and would never have terminated — caught before relying on them, replaced with exact-PID waits.
7. **Phase 2 pipeline, real data** (100 features: price/technical, index-relative, macro, regime, delivery, fundamentals, FII/DII, same-day cross-sectional; 4 purged/embargoed folds; ensemble of logistic + LightGBM + CatBoost -> meta -> calibrated). Point-in-time universe (63,083 rows, 59 names), mean across folds: **accuracy 53.3% ± 4.0, balanced accuracy 0.4997, ROC-AUC 0.520 ± 0.029, IC +0.043 ± 0.072**. Biased universe: AUC 0.531, IC +0.069. **Honest reading: no detectable edge.** Balanced accuracy of 0.4997 means the 53% accuracy is just the up-day base rate. The cost-stressed Sharpe (PIT: 0.76 / 0.45 / -0.50 at 1x / 2x / 5x costs) looks positive only because the strategy barely trades (2% daily turnover) and is net long in a rising market: an equal-weight buy-and-hold of the same universe over the same out-of-sample dates scores **0.89 (PIT) / 1.06 (biased)**, i.e. the model *under*performs holding. Survivorship bias is visible again out-of-sample (buy-and-hold 14.1% vs 11.6%/yr, biased vs PIT).
8. **Fundamentals + FII/DII ablation** (paired, identical folds, single LightGBM, 88 vs 100 features): mean IC difference **-0.0086**, per fold +0.006 / -0.072 / -0.011 / +0.043; accuracy +0.004, AUC -0.005. Sign-flipping around zero = no measurable incremental value; not grounds to promote, not grounds to remove. Caveat: DII is all-NaN in 3 of 4 folds' training windows (coverage starts 2026-06).
9. **Still open:** Phase 4 (API, monitoring dashboard, audit log, kill switch); optional refinements flagged earlier (cross-encoder reranker, learned regime model, combinatorial purged CV, fuller cost model). `TRACKER.xlsx`/`build_tracker_xlsx.py` were lost with the reduced repo and have not been rebuilt, so `TRACKER.xlsx` is stale — TRACKER.md is the source of truth.

### 2026-11-24 — Session 7 (continued): Phase 4 — operations
1. Built `ops/{audit,kill_switch,registry,service,api,dashboard}.py` + `scripts/{build_serving_artifacts,serve}.py` with no new dependencies (FastAPI/uvicorn/httpx/joblib were installed). 18 tests cover tamper detection, health rules, manual-trip persistence, registry checksum refusal, point-in-time serving (a row published after `as_of` is never used), every status path, replay (matches; detects edited features and a changed model), auth defaults and XSS escaping.
2. **Design flaw caught by a test before it shipped**: PSI is biased upward on small samples (~bins/n), so with few "current" rows the drift check reported spurious RED on identical distributions. `compute_live_health` now requires >=500 current rows, else "could not be assessed" (AMBER) — an unassessable monitor is never reported healthy *or* falsely alarming. Also fixed a misleading refusal ("no data" for a stock that simply wasn't an index member yet).
3. **Real build**: serving store 72,014 rows through 2026-11-20 (membership-filtered, unlabelled so the newest day exists); final ensemble trained on all point-in-time rows (through 2026-11-13), registered as `2026-11-13-9311548a`. End-to-end on the real service: replay matched; kill -> DEGRADED, reset -> serving; audit chain OK; dashboard renders.
4. **Honest operational findings** (not tuned away): (a) **all 50 current constituents return ABSTAIN** — the model's probabilities stay within ~0.45-0.55, exactly what the validated lack of edge predicts; the service is working, the model has nothing confident to say. (b) Health is **AMBER**: 37% of features show PSI >= 0.25 vs the training period, mostly level-type features (price/volume/macro levels, revenue/profit) that trend by nature — a known weakness of PSI on non-stationary levels. Switching those to scale-free equivalents (or excluding them from the drift check) is the principled fix; loosening the threshold to hide it is not. (c) No authentication on `/v3/analyse` itself (localhost-only by default); put it behind a gateway before exposing it.
5. **Drift check rebuilt on scale-free features (follow-up)**. The first live reading (37% of features "drifting") was traced, not tuned. Two distinct defects: (a) **unit-bearing levels** (price/volume-unit indicators, Rs-crore flows, USD-INR, Brent, VIX level, revenue/profit — 33 of 100 features) trend by nature, so PSI on them is meaningless; (b) **market-wide features** (macro, flows, regime codes: one identical value per day across 59 stocks) made ~43 days look like thousands of rows. New `scale_free_drift_table` has three tiers: `instrument` (monitored on rows), `market_wide` (auto-detected as one-value-per-day; monitored on one value per DAY over a 120-day window, needs >= 60 distinct days, adaptive bins ~1 per 20 observations because PSI's bias is ~(bins-1)/n), and `scale_dependent` (explicit regex, never monitored, listed on the dashboard). Measured false-alarm rate of the market-wide tier on stationary data: mean PSI 0.048, 2% of runs >= 0.25 (statistical test, 30 seeds).
6. **The deeper finding — backtesting the monitor itself**: even scale-free, the textbook PSI thresholds would have been **AMBER in 100% of 38 historical months and RED in 10%** — a monitor that always alarms carries no information. Cause: features are autocorrelated and move together across stocks, so the effective sample is far smaller than the row count, and PSI's 0.10/0.25 cut-offs assume independent samples. Fix: alert levels learned from the model's own history — at 54 monthly dates, current 60-day window vs an expanding reference (same relationship as live) gives the historical distribution of "share of features with PSI >= 0.25" (median 25%, max 49%); **AMBER = 90th percentile (39.9%), RED = above anything ever observed (49.9%)**. Tests pin the property: on synthetic persistent (AR(1)) features the textbook level fires >= 70% of the time vs <= 35% calibrated, yet a genuine structural break still goes RED. **Live health is now GREEN** (30% share, 40% to AMBER).
7. Honest caveats: calibration is in-sample (the model's own training-period variation), so "RED" means *unprecedented relative to what this model has experienced*, not "provably harmful"; the 33 level-type features are still **model inputs** that nobody monitors — replacing them with scale-free equivalents (e.g. flows / market cap, price / SMA) is the real fix and is not done; the latest 2026-11-23 Yahoo bar arrived with NaN prices and was (correctly) tagged FAIL and excluded, so the store ends 2026-11-20 and data-age will cross the 4-day AMBER line over long weekends by design.
8. **Level-type model inputs replaced with scale-free ones (follow-up; supersedes the caveat in item 7).** All 33 level features are gone *at the source* — no raw level is ever emitted: `sma_N`/`ema_N` -> `price_over_sma/ema{N}` (+ `sma50_over_sma200`); `macd*` -> `macd_pct`/`macd_signal_pct`/`macd_hist_pct` (÷ price); `obv`/`obv_slope`/`ad_line_slope` -> `obv_flow_10`/`ad_flow_10` (signed volume ÷ volume, in [-1,1]); `atr_14` dropped (`atr_14_pct` kept); macro levels -> `ret_1/5/20d`, `dev_252d` (log deviation from the 252-day mean) and the existing percentile; FII/DII Rs-crore flows -> flow ÷ its own trailing-60-day mean absolute flow (`*_net_rel`, `_5d`, `_20d`); raw revenue/profit/EPS -> `earnings_yield` (trailing-4-quarter EPS ÷ price), `profit_growth_yoy` (NaN for a loss-making or zero base), plus the existing margin/growth ratios. The pipeline now **asserts no scale-dependent column is a model input** (same regex the drift monitor uses — one source of truth).
9. **Property tests, not just examples**: multiplying prices by 37 and volumes by 1000 must leave every emitted technical feature unchanged (same for macro series and flows). That test immediately caught a real miss — `atr_14` (a price-unit level) was still emitted next to `atr_14_pct`. 245 tests passing.
10. **Paired validation, identical folds, two model families** (`scripts/study/run_scale_free_validation.py`; old inputs rebuilt from the same frames; pre-set non-inferiority margin AUC -0.01 / IC -0.015): LightGBM AUC 0.521 -> 0.513 (-0.008), IC +0.044 -> +0.031 (-0.013); logistic AUC 0.518 -> 0.514 (-0.004), IC +0.038 -> +0.030 (-0.009). **Non-inferior for both**, per-fold IC differences swing in sign (-0.10 / -0.01 / -0.02 / +0.08) — i.e. dropping the levels cost nothing measurable, and both sets have essentially no edge. (LightGBM's IC delta is inside the margin by only 0.002; stated, not rounded away.)
11. **Re-run locked Phase 2 result (point-in-time, 101 scale-free features)**: accuracy 54.2% (base rate), balanced accuracy 0.507, ROC-AUC 0.520, IC +0.048 ± 0.082; cost-stressed Sharpe **0.51 / -0.20 / -2.30** at 1x/2x/5x (previously 0.76 / 0.45 / -0.50) — lower, within fold noise, and still *below* equal-weight buy-and-hold (0.89). Biased universe: AUC 0.512, IC +0.031, Sharpe 1.06 / 0.62 / -0.69.
12. **Drift monitoring is now complete**: all 101 model features are monitored (78 per-instrument, 23 market-wide; nothing is excluded as scale-dependent). Thresholds recalibrated on the new model (54 monthly points, median share 27.6%): AMBER 44.8%, RED 54.8%. **Live health GREEN** (32% share). New serving model `2026-11-13-26898b08`; all 50 current constituents still ABSTAIN (no signal clears confidence 0.10).
13. Caveats: `earnings_yield` sums four quarterly EPS values and inherits the XBRL "smallest value per tag" quarterly heuristic (and mixes consolidated/standalone choices) — plausible but not independently validated; `brent_crude_dev_252d` is scale-free yet highly persistent (it tops the drift table, PSI 6.8), which the self-calibrated share-of-features rule absorbs but a per-feature alert would not; no feature selection or hyper-parameter search was done (by design); the calibration is still in-sample.

### 2026-11-24 — Session 7 (continued): robustness suite
1. Built CPCV, `ImpactCostModel`, learned GMM regime and the fast PIT dataset loader; 11 new tests (suite 256 passing). Ran `scripts/run_robustness.py` on the real 71,697-row dataset (details: `reports/robustness.md`).
2. **Findings, unflattering and unchanged in direction:** CPCV AUC 0.494 ± 0.006 across 7 paths (the earlier 4-fold AUC ≈ 0.51–0.52 was a favourable draw); strategy Sharpe 0.68 gross becomes −0.21…−0.62 net under the impact model, vs 0.77 for equal-weight buy&hold; learned regime does not beat the rule-based one (−0.004 AUC, within ~1 SE).
3. Real bug caught by running on data: `load_pit_dataset` took `sorted(glob)[-1]` of model files, which selected a stale level-based model (33 features absent from the serving store); now reads the registry `LATEST` pointer. (Same class of issue as earlier: a test on synthetic data would not have caught it.)
4. Caveats: LightGBM only (not the full ensemble); CPCV pools AUC across dates; impact coefficient 0.5 is a literature-typical default, not calibrated to NSE execution data; the strategy cost run uses 1-day holds of the 5-day-label signal.
5. **Still open:** cross-encoder reranker (Phase 3), `TRACKER.xlsx` rebuild, nested hyperparameter search.

### 2026-11-24 — Session 7 (continued): nested HPO and reranker
1. `validation/nested.py` + `documents/rerank.py` + `ndcg_at_k`; 6 new tests (suite 262 passing). Started `ollama serve` locally (models present: mxbai-embed-large, llama3.2:3b, qwen3, bge-m3, gemma3, …).
2. **Nested HPO: tuning does not find an edge** (+0.003 AUC ± 0.007 vs defaults) and the inner search score overstates honest performance by +0.0074 AUC, i.e. the selection bias the blueprint warned about is real at this signal level. Defaults stay.
3. **Reranker: modest, plausible gain** on a stricter relevance benchmark (nDCG@5 +0.031 ± 0.015). Caveats: only 40 queries (33 tied), relevance labels are metadata-derived not human-judged, one model/weight, ~4 s/query. No trained cross-encoder (not installed; would need a model download).
4. **Still open:** none of the originally listed roadmap items. Remaining ideas, none required: trained cross-encoder via sentence-transformers, human-labelled retrieval set, calibrating impact coefficient on real execution data, ensemble-level (not LightGBM-only) CPCV.

### 2026-11-24 — Session 7 (continued): date-neutral CPCV and market-neutral long/short
1. Built `cpcv_paths`/`path_metrics` and `eval/longshort.py` (+8 tests; suite 270 passing). Real runs: `reports/cpcv_full.json`, `reports/longshort.json`.
2. **The "no edge" conclusion needs one honest refinement.** Pooled metrics (AUC ≈ 0.49–0.50 in CPCV for LightGBM/logistic/ensemble) show none, but ranking stocks *within each date* shows a small positive signal: LightGBM daily IC +0.015, and a market-neutral top/bottom-quintile portfolio has gross Sharpe ≈ 1.0 with a permutation p-value of 0.025. So there is a **faint cross-sectional ranking signal, not a directional (market-timing) one**.
3. **It is not tradable as built.** Net of the impact-cost model the 5-day long/short is negative at every capital (−0.28 at Rs 10 cr); the signal's gross return (~6.7%/yr) is smaller than the cost of rebalancing it (~8.6%/yr). The only positive net result is the 20-day hold (Sharpe +0.32, +2.1%/yr), which is one of three post-hoc hold choices.
4. Caveats (do not over-read): single p = 0.025 with no correction for the ~9 portfolio variants and the many experiments run in this project (Bonferroni over the 3 quantiles alone gives ~0.07); LightGBM only for the portfolio (since extended to all model families, see `reports/longshort_models.json`); shorting individual NSE stocks overnight is not possible in the cash market (would need single-stock futures, with their own costs/basis, not modelled); 15 bps/side fixed+spread is a stated assumption, not measured execution data; hold=20 was selected after seeing results, so its +0.32 is optimistic.
5. **Not claimed:** a tradable strategy. Next steps if pursued: pre-register one hold/quantile, evaluate on untouched future data (2026-11 onwards, which accrues in real time), add a no-trade band to cut turnover, model futures costs.

### 2026-11-24 — Session 7 (continued): forward paper-trading ledger
1. Because every historical number above has been through repeated looks, built a forward test: `ops/paper.py` + `scripts/paper_trade.py` (suite 274 passing). Spec pre-registered and hashed; first book written for 2026-11-20 (ledger verified intact; re-running is idempotent).
2. **What will count as evidence**: realised net Sharpe/return of the ledger after ≥ several rebalances (20-day hold ⇒ ~1 book/month, so a meaningful sample takes **1–2+ years**). Until then the honest status stays: faint gross ranking signal, not net-profitable after costs.
3. Caveats: books use the current model version only (retraining would change `model_version` in entries; compare by version); paper P&L ignores borrow/futures basis for shorts; the ledger lives in gitignored `data/processed/` — back it up, since it is the one artefact that cannot be regenerated.

### 2026-11-24 — Session 7 (continued): label design
1. Plan-vs-disk audit found the triple-barrier labelling (claimed done in Phase 1) missing from disk; rebuilt it with volatility-scaled barriers, uniqueness weights and meta-labels (+5 tests; 279 passing).
2. Study result: label design is not the bottleneck — all variants within ±1 SE of plain direction labels; uniqueness weights are a mathematical no-op for fixed-horizon labels; meta-labelling adds nothing (+0.08 pp hit rate). Honest negative result; defaults unchanged.
3. Caveat: k=1.0 (pre-set, not tuned) leaves 57.5% of labels at the vertical barrier, so TB ≈ direction here; tighter barriers (k≈0.5) would differ more but would be a tuned choice — not explored to avoid selection.

### 2026-11-24 — Session 7 (continued): scalable retrieval
1. Built the persistent PIT vector index and embedded the full corpus (500 s); added `retrieve()` (indexed hybrid + optional LLM rerank). 283 tests passing.
2. **Honest correction**: Phase 3's retrieval numbers (MRR 0.886, my 700-doc rerank benchmark MRR 0.907) came from small pools; at full scale the same style of query scores MRR 0.47. The Phase 3 *trading* conclusion (RAG features add no incremental value) is unaffected, but the retrieval-quality headline should be read at full-scale numbers.
3. Reranker confirmed at scale (nDCG@5 +0.034 ± 0.013), still opt-in; costs ~4 s per query with `llama3.2:3b`.
4. **Retrieval levers tested**: instrument pre-filter is the dominant one (nDCG@5 0.32 → 0.71); larger candidate_k is noise; BM25-alone is weak at scale and hurts the RRF fusion; rerank adds +0.024 ± 0.013 on top of the filter. **Still open**: human-judged relevance labels (all relevance here is metadata-derived), qwen3-embedding with its query instruction prefix.

### 2026-11-24 — Session 7 (continued): retrieval tuning closed out
1. Weighted fusion (tune/holdout), BM25 grid, query rewrites, and a 3-model embedding comparison are done; adopted: dense-only for unfiltered search, BM25-heavy (w=16) with ticker-stripped queries for instrument-filtered search, mxbai-embed-large retained. 287 tests passing.
2. **What is genuinely still open** (cannot be closed by code alone): (a) human-judged relevance labels — every retrieval number here uses metadata-derived relevance (same instrument + category); (b) the forward paper-trading test, which needs 1–2+ years of real time; (c) a trained cross-encoder (needs a model download, not done without approval); (d) calibrating impact costs on real NSE execution data.

### 2026-11-24 — Session 7 (continued): content-judged retrieval, rerank model, all-model long/short
1. Built `documents/judge.py` + `scripts/study/run_judged_eval.py` (two local LLM judges, κ=0.892; 60 topical queries; pooled graded nDCG@5) and exported `reports/label_sheet.csv` (12 docs/query, `human_grade` blank) for a human to fill; `load_human_labels` overrides model grades.
2. **Finding (corrects an earlier tuning decision)**: the BM25 weight 16 tuned on metadata-derived queries is *worse* than classic RRF (w=1) on content-judged topical queries (company-only +0.056 ± 0.028) → default changed to 1.0. Reranking is a robust gain on content-judged relevance (qwen3:8b +0.075 ± 0.015; llama3.2:3b +0.050 ± 0.016) → default rerank model qwen3:8b.
3. Ran every model family through the market-neutral long/short test (`reports/longshort_models.json`): LightGBM and CatBoost carry the faint gross signal, the production stacked ensemble carries none (gross Sharpe 0.08, p=0.41). 293 tests passing.
4. **Still open** (cannot be closed by code): a *human* pass over the label sheet (the LLM-judge numbers are a proxy, κ between two LLMs does not prove agreement with people); forward paper-trading accrual; a trained cross-encoder (model download needs approval); impact-cost calibration on real execution data. A new, code-addressable item this exposes: the stacked ensemble loses the signal the tree models have — a candidate for a simpler tree-model blend instead of the 45%-data stack (not done; would need a pre-registered test on untouched data).

### 2026-11-24 — Session 7 (continued): cost calibration tooling, cost sensitivity, seed robustness
1. Built `eval/calibrate_impact.py` + `scripts/study/calibrate_impact.py` (robust fit from real fills; waiting on real fills), `scripts/study/run_cost_sensitivity.py`, `models/ensemble.py: BlendModel`, `scripts/study/run_blend_seeds.py`, `scripts/build_tracker_xlsx.py` (xlsx regen is now a script, not inline). 298 tests passing.
2. **Findings**: the cross-sectional signal is seed-robust (9/9 runs positive); a tree blend adds nothing measurable over LightGBM/CatBoost; hold-20 stays net-positive across all fee/impact assumptions at Rs 10 cr while hold-5 does not. Still not claimed as tradable: the hold/model/quantile choices were made after looking, shorting individual stocks needs futures (not modelled), and net Sharpe ≈0.3–0.7 with in-sample selection is within what a multiple-testing correction would erase.
3. **Still open**: real fills (to run the calibration), human label pass, forward paper accrual (first book 2026-11-20; next due ≈ 2026-12-18), trained cross-encoder (download needs approval).

### 2026-11-24 — Session 7 (continued): approved cross-encoder download, public-data attempts at the four open items
1. **Cross-encoders**: downloaded and evaluated MiniLM-L6 and bge-reranker-v2-m3 — consistent small gains, LLM (qwen3:8b) remains best.
2. **Real fills**: not obtainable from Yahoo or any public source; public-OHLC spread estimators are unusable as calibration (27–69 bps vs 5 assumed, biased upward). Item stays open pending broker fills.
3. **Human labels**: not obtainable from data; added a third independent LLM rater (κ 0.855 with the local judges) — a robustness check, not a substitute.
4. **Paper ledger**: refreshed data from Yahoo, added a second pre-registered arm, added `daily_refresh.py`. Accrual itself still needs calendar time (next production/blend books due ≈ 2026-12-18).
5. **Still open**: broker fills; a human label pass; calendar time. 302 tests passing.

### 2026-11-25 — Session 7 (continued): selection-aware statistics
1. Built `eval/stat_rigor.py` + `scripts/study/run_stat_rigor.py` (deflated Sharpe, effective N, bootstrap CI, sector-neutral variant). 306 tests passing.
2. **Finding (tightens the earlier conclusion)**: seed-averaged gross long/short Sharpe is 0.45–0.57 (not ≈1.0); hold-20 net +0.14 with CI [−0.76, +0.89]; deflated Sharpe ≈ 0.03 at 100 trials; sector-neutral gross ≈ 0 → the faint signal is mostly sector rotation. Earlier optimistic single-seed figures are annotated as such above.
3. **Still open**: broker fills (cost calibration), human label pass, forward accrual (paper arms are unchanged; interpret them as sector-rotation tests).

### 2026-11-25 — Session 7 (continued): evidence service
1. Built `/v3/evidence` (PIT-safe, audited, gracefully degrading), wired into `serve.py --evidence`, smoke-tested on real data; fixed two latent bugs it exposed. 311 tests passing.
2. Added `/v3/explain` (guarded generation) the same day — see its checklist entry. **Still open**: broker fills, human label pass, LaunchAgent install, calendar time for the paper ledgers.

### 2026-11-25 — Session 7 (continued): what remains needs a person
1. Built the blind labelling CLI + agreement report and a ready-to-install LaunchAgent; the agent install was blocked by the harness and is left to the user (command in the checklist entry).
2. **Cannot be closed by me**: broker fills (no public source), the human labelling pass (~15 min), the LaunchAgent install, and calendar time for the paper ledgers (next books ≈ 2026-12-18).

### 2026-11-25 — Session 7 (continued): explain faithfulness study
1. Ran a 50-question faithfulness study of `/v3/explain`; it found a real over-blocking bug in the guardrails (correct abstentions withheld) and showed the 3B model abstains on ~70% of answerable questions. Fixed the guardrail, switched the default generator to `qwen3:8b` (answer rate 29% → 50%, no unfaithful releases under the judge). 314 tests passing.
2. **Still open**: broker fills, your labelling pass, LaunchAgent install, calendar time for the paper ledgers; a stronger/human faithfulness audit of the substantive answers.

### 2026-11-25 — Session 7 (continued): refresh script verified manually; LaunchAgent still not installed
1. `scripts/daily_refresh.py` run end-to-end by hand (60 instruments refreshed, 0 failed; both ledgers intact; no rebalance due). Realised so far (2 days, noise): production gross +0.16% / net −0.01%, blend gross −0.65% / net −0.83%.
2. Retried the LaunchAgent install after the user said to make the call; the harness blocked it a second time, so it remains a user step (command in README). Until then: run `python3 scripts/daily_refresh.py` weekly (a book is due ≈ 2026-12-18).

### 2026-11-26 — Session 7 (continued): the 80%-accuracy request
1. Tested whether even the most predictable honest target (next-H-day volatility vs its trailing median) reaches 80%: 57.7% (H=5), 50.3% (H=20, worse than a naive 62.5% rule). No honest path to 80% accuracy on directional or volatility-state forecasting from this data; none claimed.

### 2026-11-26 — Session 7 (continued): LLM direction test
1. Ran the Ollama LLM (`qwen3:14b`) as a next-day direction classifier on 400 real announcements: 52.0% accuracy, AUC 0.515, below the 54% majority baseline. Request for ≥80% cannot be met honestly; documented.

### 2026-11-26 — Session 7 (continued): tasks where high accuracy is real
1. Event-type classifier 85.2% (time-split, label masked); filing QA 96.7% on 120 fresh hard-window questions after a principled recency fix (57.5% → 91.2% on the dev set). 315 tests passing. None of this changes the forecasting conclusion (no directional edge).

### 2026-11-26 — Session 7 (continued): classifier v2
1. Event classifier raised from 85.2% / macro-F1 0.81 to 91.9% / 0.929 (14-way) and 97.0% / 0.971 (merged taxonomy) after fixing measurement flaws (information-free texts, a 6-example class, NSE taxonomy drift) and adding char n-grams, SVM and more data; the conservative v1 figure is kept in the record. The forecasting conclusion (no directional edge) is unchanged.

### 2026-11-26 — Session 7 (continued): classifier productised
1. Saved model + `/v3/classify`; selective prediction lifts accepted accuracy to 99.5% (94% coverage) on the untouched test period. 318 tests passing.

### 2026-11-26 — Session 7 (continued): recency-aware retrieval
1. Added an opt-in recency boost to retrieval and the evidence/explain request (`prefer_recent`); holdout retrieval hit-rate 0.90 → 1.00 and end-to-end filing-QA 99.2% on 120 fresh questions. 319 tests passing. Benchmark rewards recency by construction; not measured on historical-filing questions.

### 2026-11-26 — Session 7 (continued): weakest QA row lifted
1. Default pipeline (no flags) now 100% on a fresh 120-question draw and 99.1% on historical-period questions; fixes: temporal intent (anchor vs recency), guardrail overlap meta-word handling, former-names hint. 322 tests passing.

### 2026-11-26 — Session 7 (continued): topical retrieval + answer quality
1. Category routing (+0.028 nDCG@5; 0.768 with rerank), abstention-detector fix, number-grounding fix, overlap guardrail rebuilt and calibrated (faithful pass 100%, planted-fabrication block 95.7%), prompt change; explain answer rate (qwen3:8b) 46–50% → 54%, qwen3:14b 61.5%. 325 tests passing.
2. **Open**: lexical guardrails cannot catch fabrications built from evidence words ("wrong category" leaks 21% in the probe); a faithfulness model (NLI) would; answer rate is bounded by boilerplate evidence.

### 2026-11-26 — Session 7 (continued): pretrained models
1. Pretrained NLI (DeBERTa-v3) lifts planted-fabrication blocking 95.7% → 99.9% at a cost of ~14% of real faithful fact-stating answers (3 of 21; first reported as half from a replay on the wrong packs) → opt-in strict mode only. FinBERT and Chronos-Bolt: direction accuracy 50–53%, at chance. 326 tests passing.

### 2026-11-26 — Session 7 (continued): digest fallback
1. Gated deterministic digest fallback in `/v3/explain`: answer rate on answerable packs 54% → 76.9%, all released answers faithful. Corrected two replay measurements that had used the wrong packs (NLI veto cost 14%, not half). 327 tests passing.

### 2026-11-26 — Session 7 (continued): the 75–80% direction request
1. Found the one legitimately high-accuracy direction signal: the S&P 500's sign predicts the Nifty's next opening gap 78% (|S&P| ≥ 0.5%, 54% of days) to 85% (≥ 1%, 26%); the tradable part (open→close) is at chance (47–48%), close-to-close 58–72%. Built `ops/overnight.py` + `scripts/overnight_signal.py`. 329 tests passing. Tradable direction accuracy is unchanged (~50%).

### 2026-11-26 — Session 7 (continued): intraday direction
1. Hourly-bar test (decision after the first/fourth hour → close): 51% accuracy, AUC 0.51, at chance; naive intraday momentum 49–50%. Tradable direction remains ≈ 50% at every horizon tested.

### 2026-11-26 — Session 7 (continued): AUC push
1. Pre-open model with US indices, VIX, dollar, Brent, gold, US yields, USD/INR: index opening-gap AUC 0.75 (accuracy 68.6%, 88% in the most confident quarter); stocks gap AUC 0.69; close-to-close AUC 0.60 / 0.56; open-to-close AUC ≈ 0.50. Tradable direction unchanged.

### 2026-11-26 — Session 7 (continued): stock-level pre-open v2
1. Betas/sector/calendar features move stock gap AUC only 0.691 → 0.696 (saturated near 0.70); tradable direction AUC 0.50–0.52.

### 2026-11-27 — Volatility forecasting v2
1. Built range-based HAR features, a linear + shallow-tree blend, purged walk-forward with block-bootstrap intervals, a live forecaster with forward ledger and `GET /v3/volatility`; 335 tests pass.
2. 5-day AUC 0.671 vs persistence 0.598 (CI of gain +0.056..+0.089). 20-day AUC 0.702 vs 0.669 (CI spans zero; threshold accuracy slightly below persistence). Replaces the earlier 20-day result where the model lost to the naive rule (rows and features differ, so not a paired comparison).
3. Chronos-Bolt zero-shot is competitive (0.638 / 0.676) on non-overlapping dates; averaging is a candidate to test forward only.
4. `daily_refresh.py` now refreshes macro/VIX too (not yet run); open: forward ledger needs months before it says anything.

### 2026-11-27 — Volatility: ablation, expected-move ranges, portfolio use
1. Pre-set adoption rule (AUC gain CI above zero at both horizons): delivery, announcement counts and FII/FX/Brent all rejected (`reports/vol_ablation.json`).
2. 90% ranges from the forecast are narrower than EWMA/trailing ones (significant pinball gain at 5 days only) but under-cover (88.7% / 87.1%); `reports/vol_ranges_h*.json`.
3. Inverse-forecast-volatility portfolios do not meaningfully beat equal weight; they do beat inverse-trailing-volatility with less turnover.
4. Live forecasts now carry the range and the forward ledger grades its coverage.

### 2026-11-27 — Volatility: calibration follow-up and dashboard
1. Adaptive conformal ranges: coverage 88.7→89.8% (5d), 87.1→89.0% (20d), but 20-day pinball 1.8% worse than static, over the pre-set 0.5% limit: not adopted (`reports/vol_calibration.json`).
2. Walk-forward Platt recalibration: Brier score not improved at either horizon: not adopted.
3. Dashboard shows volatility forecasts and ranges; hidden while the kill switch is tripped.

### 2026-11-27 — Volatility: AUC search with holdout
1. Development winners: 5-day four-model ensemble with Chronos feature, 20-day blend with Chronos feature. Holdout gains +0.0038 and +0.0067, both intervals include zero: not adopted (`reports/vol_auc_search.json`).
2. Bug: importing PyTorch before LightGBM deadlocked the run on macOS (0% CPU for 26 minutes). Chronos features are now computed in a separate process and cached.

### 2026-11-27 — Volatility: 2008–2020 training history adopted
1. Downloaded (approved) Yahoo daily bars for 57 pool stocks plus India VIX; no pre-2021 data for ETERNAL and JIOFIN.
2. Passed the pre-set rule: AUC 0.671→0.684 (5d), 0.702→0.739 (20d) on identical rows; 20-day R² 0.143→0.325. Live forecaster now trains with it; ranges recalibrated.
3. Open: older rows are survivorship-biased (training only); inverse-volatility portfolio still does not beat equal weight; first `v3-history` ledger entry awaits a new data date.

### 2026-11-27 — Volatility: second AUC search with history
1. 20-day extra features passed the holdout rule (0.7632→0.7761, gain CI +0.007..+0.029) and are live; 5-day winner did not pass. Ledger tag `v4-history-extra`.
2. Direction with history and extra features: AUC 0.49-0.52, no edge.
3. Bug: the Chronos step segfaulted when LightGBM was imported in the same process; moved to `scripts/oneoff/build_chronos_history.py`. `run_vol_auc.py`'s one-time Chronos step has the same weakness on a clean cache.

### 2026-11-27 — Volatility: AUC round 4 (selection on 2008-2020 only)
1. 15 candidates per horizon; nothing adopted. 5-day 0.6843→0.6890 (CI -0.0003..+0.0095); 20-day winner collapsed to 0.639 vs 0.750.
2. Design flaw found: the rank-average `combo` candidate ranked within validation blocks (non-causal). Plan and full trial log: `docs/AUC_PLAN.md`.

### 2026-11-27 — Volatility: AUC round 5 (US and index features)
1. Approved download of S&P 500, US VIX and Nifty 50 index; joined on publication time. Nothing adopted (`reports/vol_auc_search4.json`).
2. Standing result: 5-day AUC 0.684, 20-day 0.750. Next candidates need intraday data or the forward ledger.

### 2026-11-27 — Volatility: AUC round 6 (intraday data)
1. Streamed approved minute data into daily summaries (59 symbols, 2022+); cross-checked against daily bars.
2. Not adopted: 5-day 0.700→0.701 on the confirmation half (CI -0.007..+0.010); 20-day worse in selection. AUC stays 0.684 / 0.750.

### 2026-11-27 — Volatility: AUC round 7 (board-meeting dates)
1. Fetched approved NSE board-meeting intimations; 5-day AUC 0.6843→0.6910 passed the rule and is live (ledger tag `v5-history-events`); 20-day 0.7502→0.7485, not adopted.
2. `daily_refresh.py` now refreshes the meeting dates (not yet run end to end).

### 2026-11-27 — Volatility AUC round 8 (option-implied) and web app
1. Option features not adopted (worse on the selection half; +0.003 to +0.004 on the confirmation half). AUC stays 0.691 / 0.750.
2. Web app added (`nifty_analyser/web/`, `ops/web.py`): Today, stock, Filings, Model, System; served by `scripts/serve.py` on localhost; no authentication.
3. Bug found in browser testing: chart axis labels rendered as text (shallow flatten); fixed.
4. Added Portfolio page and `GET /api/portfolio`: forecast volatilities with past-year correlations (bell-curve swing figures are approximate and not separately validated).
5. Portfolio swing backtest: bell-curve "1-in-10" held 83% (5d) / 88% (20d) of the time; now uses the measured multiplier. Added offline app shell (service worker; API never cached).
6. Added the Ask page over `/v3/explain`; answers are shown only with their sources and the guardrail outcome. Bug found in browser testing: sources were numbered in retrieval order while the model cites newest-first; fixed.
7. Added a refresh button (same-origin only, one run at a time, audited), a Host-header check and a Mac launcher. The full refresh has not been run from the button.

### 2026-11-27 — First real refresh from the app work: two data-timing bugs
1. During market hours Yahoo's unfinished bar would have been stored as final; ingestion now drops rows not yet knowable (found before the run).
2. Yahoo lacked the 26 Nov bar for 10 members, so forecasts covered 40 names; forecasts now require 95% coverage of that date.
3. The 26 Nov 40-name entries remain in `vol_ledger.jsonl` (append-only; backup of the pre-run ledgers in `data/processed/backup/`).
4. Web: per-stock forecast-vs-actual charts and a reliability table (from backtest files; the live forward record is separate). Bugs found in browser testing: nested sections dropped by one-level flattening; app files now sent with no-cache so updates appear.
5. Web: upcoming announced meetings on Today; CSV export (formula-injection safe).
6. Web: biggest changes since the previous recorded forecast (a model update between dates also shows up as change).
7. Web: plain-language guide page.
8. Web: two-stock compare page.

### 2026-11-27 — Plan, documentation and web features
1. Added `docs/PLAN.md`, `ARCHITECTURE.md`, `OPERATIONS.md`; generated folder READMEs, report index and `API.md` (`scripts/build_docs.py`, checked by `tests/test_docs.py`).
2. Refreshed the stale README status banner. Older README sections remain as history.
3. Web: watchlist highlights on Today; filing category filter.
4. Web: per-stock live record (pending or graded) and a ledger backup download (`GET /api/backup`).
5. Web: data-source freshness panel. Company filings are not refreshed by the daily job.
6. Daily refresh now adds new filings (first run: 92 new, 58,537 total; 51 new texts embedded). Pre-run copy in `data/processed/backup/`.
7. Web: latest filings for watched stocks on Today.
8. Web: per-page titles, skip link, focus moves on navigation (not tested with a screen reader).
9. Web: paste-to-import holdings.
10. Web: Cmd-K stock switcher, price range control, reload of stale tabs (the 10-minute reload is not exercised by a test).
11. Web: past two-session moves around results meetings (descriptive, small samples, not a forecast) and sector averages.
12. Web: printable summary; ledger and price files cached by modification time.
13. Web: save/restore of watchlist and holdings (restore merges), adjustable alert level.
14. Added `scripts/smoke_web.py` and `docs/SECURITY.md`.
15. Web: board choices persist.
16. Bug: `requirements.txt` lacked web and serving packages, so a fresh install would fail; completed, optional research packages split out, and a test guards it. A fresh virtual-environment install has not been tried.
17. Launcher prefers `.venv` and names missing packages (syntax-checked, not run from Finder).
18. Web: market mood (India VIX) and per-stock volatility rank; descriptive, not forecasts.
19. Web: keyboard control for charts (not tested with a screen reader).
20. Web: portfolio linked pairs and removal what-if; range grading on saved forecasts.
21. Web: loading message and retry button.
22. Web: sector page and `GET /api/sector/{name}`.
23. Web: Content-Security-Policy and related headers.
24. Web: portfolio CSV export (syntax-checked, not clicked in a browser).
25. Web: recent audit activity (time and kind only).
26. Web: refresh reminder on Today.
27. Web: load more filings.
28. Added `scripts/forward_report.py`.
29. Hosted read-only snapshot: https://nifty-tremor.vercel.app (scripts/export_static.py). Not auto-updated; forecasts withheld after 5 days; Ask, refresh and backup are local only.
29. Static read-only export for Vercel (owner's work): `scripts/export_static.py`, `static_shim.js`; security notes and plan updated.
30. Checked the static export locally (13 pages, 50 stocks). It included the audit activity list; now omitted. The live site still has the old export until redeployed.
31. Daily publish: scripts/daily_publish.sh (refresh, export, deploy, live check) run by a desktop app scheduled task; launchd was tried and blocked by macOS. Redeployed with data to 2026-11-27; hosted copy now omits owner activity. Node tests cover the browser-side portfolio and staleness code.
32. Web: meetings calendar page, grouped by date; checked with injected data (current data has no announced meetings).
33. Web: shareable watchlist link and page description tags; shared page checked in a browser (the copy-link button not clicked).
34. Web: download a stock's prices and past test forecasts as CSV (checked in a browser).
35. Web: sort Today by lowest chance or furthest above the stock's own usual volatility.
36. Web: download shown filings as CSV; add watched stocks to the portfolio at one amount each (both checked in a browser).
32. Web: live record page and `GET /api/record` (also exported to the hosted snapshot).
33. Web: live record shows range hits and exports CSV.

### Hardening backlog
| ID | Task | Status | Priority | Notes | Updated |
|---|---|---|---|---|---|
| H-01..H-05 | Crash, partial-file, error-page, contrast and date-range bugs (BUGS.md B-01..B-06) | VERIFIED | high | tests plus route fuzzing | 2026-11-28 |
| H-06 | Tolerate a half-written last log line | VERIFIED | high | | 2026-11-28 |
| H-07 | One refresh at a time across processes | VERIFIED | high | | 2026-11-28 |
| H-08 | Fuzz hosted browser shim inputs | VERIFIED | medium | | 2026-11-28 |
| H-09 | Deduplicate tests and tidy long lines | SUPERSEDED | low | | 2026-11-28 |
| H-10 | Split web/app.js into modules | SUPERSEDED | low | | 2026-11-28 |
| X-01 | Off-machine ledger backup | BLOCKED | high | owner: where should it go? | 2026-11-28 |
| X-02 | Unattended refresh via launchd | BLOCKED | medium | owner: install the job? (a desktop task already publishes daily) | 2026-11-28 |
| X-03 | Human relevance labels | BLOCKED | low | owner: run scripts/oneoff/label_cli.py | 2026-11-28 |
| H-11 | Route timing pass | VERIFIED | medium | record grading cached | 2026-11-28 |
| H-12 | Fresh-environment install check | SUPERSEDED | low | owner: allow downloading all packages into a new environment? | 2026-11-28 |
| H-13 | Dark-theme contrast audit | VERIFIED | low | all >= 4.5:1 | 2026-11-28 |
| H-14 | Warm the scorecard at start-up | VERIFIED | low | | 2026-11-28 |
| H-15 | Guard price history against truncated downloads | VERIFIED | high | B-11; a real vendor truncation has not been observed | 2026-11-28 |
| H-16 | Lint and security pattern pass | VERIFIED | medium | no linter installed; own checks in tests/test_lint.py | 2026-11-28 |
