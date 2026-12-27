# Claims register: what may be said, what may not

Reader: anyone writing the README, the app text, a post or a demo script. Question: is this claim allowed today, and what would unlock it? Decisions, risks and glossary live in [../blueprint.md](../blueprint.md) (sections 12, 13, 14, Glossary); counts live in [STATE.md](STATE.md).

| ID | Claim | Status | Evidence or what is missing | Unlock |
|---|---|---|---|---|
| C-01 | The 5-day volatility model keeps skill on stocks it never trained on | May say, with numbers | Pooled AUC large 0.674, mid 0.662, small 0.657, Holm p < 0.001, run once under [UNSEEN_RULE.md](UNSEEN_RULE.md) (T-154, `reports/vol_unseen.json`) | n/a |
| C-02 | It ranks stocks well within one day | Weak, say so | Within-day AUC 0.59 to 0.61; 2023 and 2024 weakest (0.61 to 0.63) | Better within-day features, tested under a pre-written rule |
| C-03 | The model has been proven on the last 12 months (from 2025-12-16) | Must not say | Holdout is unopened by design | Open it once per rule, at the end |
| C-04 | Mid and small stocks can be ranked to beat the group after costs | Must not say | Rule [GATED_STUDY_RULE.md](GATED_STUDY_RULE.md), run in `reports/rank_study500.json` (T-150): evidence flag false for all 4 tests; e.g. mid momentum confirm net excess -0.43% a week, interval [-0.84%, -0.09%] | Net excess above zero in dev and confirm, Holm-corrected |
| C-05 | Any intraday pattern or flag "worked" | Must not say | No cell has reached E3; studies T-174, T-175 found 0 E2/E3 after FDR and costs; T-184/T-187 grid had 12 E2, 0 E3 ([INTRADAY_RULE.md](INTRADAY_RULE.md)) | E3: FDR on fit, Holm on confirm, positive on the holdout opened once |
| C-06 | Any result on the Yahoo 5m/15m store passes E3 | Impossible today | About 60 sessions only; no holdout can exist | 12+ months of data, or use the research set |
| C-07 | Anything here is a signal, advice or an order | Must not say | R-18, D-013: outputs are conditional statistics; the app never places orders | Not unlockable by this project |
| C-08 | "All tests pass" | Say only with the count and date from STATE | see [STATE.md](STATE.md) | Rerun on a clean tree |
| C-09 | Intraday data may be published | Must not say | D-014: local only | Licence review, owner asks |
| C-10 | The next candle's colour or direction can be called | Must not say | An exploratory run found green shares near 50% (`reports/next_candle_exploration.json`) | A rule written first, then a pass on unseen data; D-013 still bars showing it |
| C-11 | A machine-learning model forecasts the next candle's size much better than a simple formula | Must not say | [NEXT_RANGE_RULE.md](NEXT_RANGE_RULE.md): gain 0.03% to 2.4%, below the 3% mark (`reports/next_range.json`) | A new rule and unseen data |

Banned until evidence exists: accurate, robust, profitable, beats the market, predicts, signal, tip.
