# Builder b, swarm 7
- F-604 done: mix figures for holdings outside the Nifty 50. T-302 per-stock losses could not support a mix, so a rule was committed (docs/QUANT_RULE.md) and run once on 2025 data without the holdout: all, large, mid, small passed (breaches 6.8, 4.9, 6.0, 7.5 per 100 against 5; intervals all contain 5). reports/mix500_study.json; POST /api/quant/mix500; Portfolio page section (needs --quant). Not tested on held-back data. Not viewed in a browser.
- Index range record: scripts/daily_refresh.py now runs record_index_range.py after the index refresh; a refusal or crash is printed only and never fails the refresh. No launchd change.
- B-305 re-applied: next year's announced ex-dates are fetched (an empty next year does not abort). Alters forward-test inputs; separate revertible commit.
- B-306 re-applied: both meeting fetches ask 120 days ahead. Alters forward-test inputs (the models' meeting features); separate revertible commit. Both are the last two commits.
