# Show the Nifty 50 index range forecast? (2026-12-26)

**Recommendation: do not show it in the app yet.** Keep it as a study result and start a forward record.

The linear model passes [its rule](../INDEX_RANGE_RULE.md) ([result](../../reports/index_range.json)): pinball loss 3.5% below
EWMA on 2021 to 2025 (interval entirely below zero) and 7.8% below on the holdout, with the 80% band holding 79.8% and 83.3%.
The reasons to wait:

- The rule itself says the confirm window was not untouched as an idea and that a forward record would still decide. There is none.
- The holdout (251 sessions) has now been opened once and cannot test anything again.
- The practical gain is small: the confirm band averages 1.038% wide against 1.071% for EWMA.
- The inputs come partly from Yahoo, whose terms do not allow redistribution (see [data_feeds.md](data_feeds.md)).

To revisit: write a forward rule first (sessions required, pass test), log each day's band and EWMA's before the next open, and
decide from that log. If it passes, show it in the local app only, labelled as an 80% range estimate with its measured coverage,
with no direction implied.
