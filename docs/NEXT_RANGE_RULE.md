# Next-candle range: rule written before the run (2026-12-27)

First step of `docs/reports/INTRADAY_ALERTS_DRAFT.md` phase 1. Follows `docs/INTRADAY_RULE.md` for windows and purge.
The exploratory script `scripts/study/explore_next_candle.py` had already looked at the same confirm window with a two-number fit, so confirm is not unseen.

- **Data:** research set, 5-minute bars, 58 names. Frames 5m, 15m, 30m, 1h, 4h built from them, anchored 09:15. 3m is not available.
- **Outcome:** ln((high - low) / open) of the next bar of the same session. The first bar of a day is not forecast here.
- **Windows:** fit 2022-01-03 to 2024-12-24; confirm 2025-01-02 to 2025-11-13. The holdout from 2025-11-14 is not read by the script.
- **Forecast:** the 10%, 50% and 90% quantiles.
- **Baseline A:** quantiles for this stock and time slot on the fit window.
- **Baseline B:** a linear fit on the current bar, the last 12 bars and the same slot yesterday, each against its slot's usual, plus fit residual quantiles.
- **Candidate:** LightGBM quantile regression, settings fixed in the script, one model per frame and quantile, no tuning on confirm.
- **Pass, per frame:** on confirm, mean pinball loss at least 3% below the better of A and B, the 95% interval of the gain above zero
  (1,000 bootstrap resamples of whole dates), and the 10-90 band holding 75% to 85%.
- A pass only allows the frame to go on to the holdout, opened once, later. Nothing is shown in the app from this run. Failures are recorded.
