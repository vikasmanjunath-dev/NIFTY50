# Experiment register (T-258)

One row per study run that could lead to a shown number. A report without a row does not count. Count the rows before believing a gain: many trials find luck.

| Date | Study | Rule file | Rule sha256 (first 12) | Data read | Trials | Verdict |
|---|---|---|---|---|---|---|
| 2026-12-25 | rule-odds simulation (`scripts/rule_power.py`) | none (describes rules) | - | prices to 2024-12-31, back-test forecasts 2022-2026 | 1 | several targets cannot be judged in a year |
| 2026-12-25 | loss figure, 1 and 5 day (`scripts/run_var_study.py`, var_study) | docs/QUANT_RULE.md | 692e06d3616d | 2009 to 2025-12-15, holdout not read | 8 candidates | 1-day: Student-t and pooled filtered beat the baseline by about 0.4 bp; 5-day: keep baseline. An earlier run the same day was void (B-103) |
| 2026-12-25 | beta, next 63 sessions (`scripts/run_beta_study.py`, beta_study) | docs/QUANT_RULE.md | 692e06d3616d | 2009 to 2025-12-15, holdout not read | 2 candidates | shrunk beta adopted on 8 confirm dates (weak: no clear gain on development); K-11 not triggered |
| 2026-12-25 | mix co-movement, 5-day (`scripts/run_cov_study.py`, cov_study) | docs/QUANT_RULE.md | 692e06d3616d | 2022-04 to 2025-12-15 | 2 candidates | EWMA correlation with level correction adopted (std 0.93 vs 1.16). Adoption test was coded stricter than the rule and was aligned to the rule after the result was seen |
| 2026-12-25 | holdout for loss, beta, mix (`scripts/run_holdout.py`) | docs/QUANT_RULE.md | e0f57a90c566 | 2025-12-16 to 2026-12-24 | 1 run | all four pass; beta and 1-day loss gains small |
| 2026-12-25 | mix 5-day loss multiple (`scripts/run_mixvar_study.py`, mixvar_study) | docs/QUANT_RULE.md | d3628189ada9 | 2022-04 to 2025-12-15 | 3 candidates | Student-t adopted (breaches 4.4% on 2025); not tested on held-back data |
| 2026-12-25 | loss figure for the 500 names by segment (`scripts/run_var_study.py --500`, var_study500) | docs/QUANT_RULE.md | 600599575877 | 2021-01-01 to 2026-12-24, holdout opened once | 5 candidates x 6 cells | all six cells pass confirm and holdout; holdout breaches 5.5 to 6.2% against 5%, so figures are slightly low; today's members only |
| 2026-12-25 | Nifty 50 index next-day range (`scripts/run_index_range.py`, index_range) | docs/INDEX_RANGE_RULE.md | 1077e827220f | 2008 to 2026-12-24, holdout opened once | 2 candidates | passes: linear quantile regression beats EWMA by 3.5% on confirm (difference -0.29 bp, interval -0.56 to -0.08, coverage 80%) and 7.8% on holdout (251 sessions). Small gain, Yahoo prices, not shown in the app |
| 2026-12-25 | 500-track forward grading and K-5 recheck (`scripts/report_forward500.py`, forward500) | docs/FORWARD500_RULE.md | 8b70bdd09b27 | ledger of 6 data dates, prices to 2026-12-24 | 1 | not judged: 1 matured in-time date of 60 needed (438 forecasts); 1 more date excluded as saved late |
| 2026-12-25 | filing warning flags (`scripts/run_flag_study.py`, flag_study) | docs/FLAG_RULE.md | 66cb8f870a37 | 62,666 filings, 2021-01 to 2026-12-25; 200 sampled | 1 | not measured: no human labels yet; all four flags hidden. Pledge matched only 13 filings, under the 30 needed, so it stays null |
