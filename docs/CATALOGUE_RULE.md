# Rule for the catalogue measurement tables (committed before the script runs)

For `scripts/study/run_catalogue_tables.py`. The numbers feed descriptive cards; none may become a direction or buy/sell signal (D-013, R-18).

**Not clean evidence.** An exploratory look at the same 2022 to 2025 bars happened first (private notes), so 2025 is a repeat period,
not an untouched one. The holdout from 2025-11-14 is not read.

**Data.** 5-minute research bars and Nifty 50 pool filings, both cut at 2025-11-13. Filing time is `available_time`.
Fit 2022-01-03 to 2024-12-31; check 2025-01-01 to 2025-11-13.

**Usual.** Range `(high-low)/open` and volume, per stock and slot: median of the previous 60 sessions (at least 20), today excluded.
"Busy" thresholds (top tenth for one bar, top tenth for the first 15 minutes, top fifth for a rest-of-day mean) are quantiles of the fit period only.

**Event.** Filings of one stock closer than 30 minutes form one event, at its first `available_time`; its type is the highest-ranked
group among its filings (order of the list in the script). In hours: 09:15 to 15:30 of a session, by the bar containing the time.
Outside hours: the next session's first 15 minutes.

**Tables and pass marks**
1. Impact score: share of fit events that were busy, by type and time of day (type alone when the cell has under 100). Pass: AUC on check
   with a day-block 95% interval wholly above 0.60. Under 30 events: no score.
2. Size: median and quartiles of the range multiple, by type, at the filing bar and 1, 3, 12 bars later. Descriptive.
3. Gap fill: days with no filing since the previous close, gaps adjusted for splits and bonuses, buckets 0.25/0.5/1/2/5%, by side.
   A bucket whose two periods differ by more than 10 points is marked unstable.
4. In play: 5 names picked at 09:30 by first-15-minute volume and range multiples; share staying in the busy fifth after 09:30 minus the
   all-name share. Pass: check period excess, day-block interval above zero. Also with volume from 09:20 and 09:25 only (live feed lacks the 09:15 bar).
5. Price before a filing: share of in-hours events (slot 4 on) where the 20 minutes before had an absolute return, raw and market-adjusted,
   of at least 3 times usual; beside the same share at the same stock and slot on days with no filing. Descriptive.
6. Results days announced before the open: day range multiple, median, quartiles, share in the busy fifth. Descriptive.
7. Post-results drift (research only, never shown): first move = open of the filing bar to close of the next bar, market-adjusted, over 0.75%;
   outcome = the next 12 bars in the same direction, less 20.6 bps. Pass: mean net above zero with day-block 95% interval above zero in both periods.

Added after the first run (context, no pass mark): the same busy share for any moment, filing or not, printed beside the score.

Intervals: day-block bootstrap, 1,000 resamples, seed 0. Failures are reported as they come.

## Second batch (rule added before `run_catalogue_tables2.py` ran; same data, windows and "usual")

8. Range cone: from bar k, (high-low of the bars after k) / open / usual day range (median of previous 60 sessions). Quantiles 20/50/80 per bar from fit. Pass: on check the 20-80 band holds 55% to 65% of days and the median has 45% to 55% below it, at every half hour.
9. Level touch: at 10:15, 12:15 and 14:15, chance that the rest of the day makes a new day high (low), by distance of the last close from that high (low) in units of the usual day range: under 0.1, 0.1-0.25, 0.25-0.5, over 0.5. Pass for a cell: fit and check differ by 5 points or less; cells that fail are marked unstable. A statement about touching a level, not about direction of the next move.
10. Regime: previous session's India VIX close as a percentile of the 250 closes up to it; calm under 33, stressed over 80. Day range multiple by regime. Pass: check median stressed/calm ratio above 1.1.

## Third batch (added before `run_catalogue_tables3.py` ran; same data and windows)

11. Sympathy (A12): after an in-hours results event of one stock, the range multiple of the other stocks of the same industry (NSE index list `Industry` column) at the filing bar and the next, and over the following hour, with no filing of their own that day. Compared with the same stocks and times on the 5 nearest earlier sessions with no results event in the industry. Pass: mean of the event's peer median minus the matched median above zero with day-block 95% interval above zero in both periods.
12. Unexplained moves (A13): of 20-minute windows (non-overlapping, from 09:35) where a stock's absolute return is at least 3 times usual raw and market-adjusted, the share with a filing of that stock between the previous close and the window's end. Descriptive.
