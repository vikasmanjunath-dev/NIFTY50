# Intraday alerts: draft design (2026-12-27)

Status: **draft for the owner to choose from. Nothing here is built.** Timeframes: 3m, 5m, 15m, 30m, 1h, 4h only.

## 1. Read this first: what the data already says
Your example was: "at 9:30, for this stock, over the past 3 years, if this candle prints, what is the chance the next one closes green?"
I measured it on the stored minute data: 58 stocks, 956 sessions, fit 2022 to 2024, checked on 2025 up to 2025-11-13. The last 12 months were not read
and stay available for a proper test. Script: `scripts/study/explore_next_candle.py`; numbers: `reports/next_candle_exploration.json`.

| Frame | Next candle green, 2025 | Best 1% of stock + time + shape cells, 2022-24 | The same cells in 2025 | Gain in predicting next candle's size | Median move vs cost |
|---|---|---|---|---|---|
| 5m | 50.2% | 65.1% | 51.7% | 11.2% | 5.6 bps vs 20.6 |
| 15m | 49.7% | 70.2% | 48.5% | 10.4% | 10.9 vs 20.6 |
| 30m | 49.7% | 70.7% | 50.7% | 9.8% | 15.5 vs 20.6 |
| 1h | 49.8% | 70.5% | 53.3% (20 cells) | 9.3% | 20.2 vs 20.6 |
| 4h | 46.7% | 59.6% | 50.1% (20 cells) | 4.9% | 32.4 vs 20.6 |

"Size" is high minus low; the gain is the drop in error when the current bar's size is added to "usual for this stock at this time of day".
3m was not measured: it needs the 1-minute rows, which were not kept (section 6).

What follows from it:
- **A 70% cell is what luck looks like** when thousands of cells are searched. A screen that printed it would have been wrong about half the time the next year.
- **Direction of the next candle is close to a coin flip** at every frame. There are small repeatable tilts (after a green 15m candle the next is green
  48.6% on fit and 49.0% in 2025), far too small to pay costs. The project's earlier studies agree (`reports/intraday_direction_gate.json`, `pretrained_direction.json`).
- **Size is predictable**, and so are volume and range for the rest of the day. That is where a serious product earns its place.
- These are exploratory figures. No rule was written first and no permutation test was run, so they are not evidence under `docs/INTRADAY_RULE.md`.

So the design shows direction odds honestly, with their sample and both periods, and builds the **alerts** on what can be forecast.

## 2. The session, per frame
NSE runs 09:15 to 15:30, 375 minutes. Bars are anchored at 09:15, so the longer frames end short and must be labelled.

| Frame | Bars a day | Note |
|---|---|---|
| 3m | 125 | |
| 5m | 75 | |
| 15m | 25 | |
| 30m | 13 | last is 15 minutes |
| 1h | 7 | last is 15 minutes |
| 4h | 2 | 09:15-13:15, then 135 minutes. About 500 bars a year per stock: too few for a per-stock deep model; statistics only |

## 3. Features
Every figure carries its class (E0 to E3, `INTRADAY_RULE.md` §4), its sample size and the period it was checked on.

### F1. Next Candle card (the core screen)
For the chosen stock and frame, updated at each bar close (the figures below are made up to show the layout):

```
RELIANCE  15m  bar closed 09:45
NEXT CANDLE            09:45-10:00
  Range    0.31% - 0.62%  (8 in 10)     usual at this time 0.41%   ▲ wider than usual
  Volume   1.8x usual for this slot
  Green 48%   Red 50%   Flat 2%         n=1,412   2022-24: 49%   2025: 48%   "no usable edge"
  After this shape (bear engulfing): green 51%  (n=63, E0: too few to read)
```
- Direction is always shown with n and both periods. When the interval includes 50% the card says "no usable edge" beside the number.
- Ship test: range band holds 75-85% on confirm and holdout; pinball loss at least 3% below the time-of-day profile.

### F2. Range cone
Quantile bands for the next 1, 3 and 6 bars, drawn ahead of the last candle. Same model as F1, multi-step. Test: coverage per horizon.

### F3. Burst alert ("this stock is about to get busy")
Fires when the forecast next-bar range is in the top tenth for that stock and time.
`INFY 5m · expected range 2.4x usual · volume 3.1x · since 11:05`
Test: of alerts fired, the share followed by a top-tenth bar, against the base rate of 10%. Ship at 3x the base rate or better.
Already measured here: after a 5m volume spike the next bar is about 58% wider than usual (`reports/intraday_spikes.json`, 41 sessions, one window, class E2).

### F4. Level-touch odds
"Chance price reaches the day's high / low / VWAP / opening-range edge / yesterday's close before 15:30." This is a range question, not a direction one,
so it can be forecast and checked for calibration (Brier score, reliability curve). Most useful single number for placing targets and stops.

### F5. Unusual now
Relative volume, range and trade count against the same slot's history, split into market, sector and the stock's own part (the app already does this daily).
Attach any filing or board meeting of the day. Extends the existing volume clock, which passed its holdout at 10:30 for the 58 large names (`docs/AUC_PLAN.md`).

### F6. Sessions like this one
Find the 50 past sessions whose first N bars look most similar (embedding distance), and show what followed as a fan of paths with the spread of outcomes.
Shows uncertainty better than one probability. Never shows fewer than 30 matches. Test: the fan's coverage.

### F7. Six-frame board
One row per stock, one column per frame: last candle's colour, range against usual, position against VWAP. Description only, no combined score.

### F8. Cost gate
Every alert prints the expected move and the round-trip cost (`features/intraday_costs.py`). If the expected move is below the cost the alert is greyed:
"moves this small do not cover charges". By default those do not notify.

### F9. Size and stop from the forecast
Given rupees at risk, position size from the forecast range, not from a fixed percentage. The arithmetic exists on the stock page for daily ranges.

### F10. Alert engine
| Item | Design |
|---|---|
| Rules | per stock and frame: burst, unusual volume, level near, level broken, range outside forecast |
| Budget | a cap per day (default 10); ranked by how unusual; repeats merged for 30 minutes |
| Delivery | in the app and a macOS notification |
| Freshness | each alert shows bar time and delay; none is sent on a bar older than one frame |
| Safety | the existing kill switch silences everything; quiet hours |
| Scoring | every alert is written to a hash-chained ledger when sent and graded at bar close; the app shows its own hit rate |

The last row matters most: an alert product that publishes its own record is rare, and this project already has the ledger.

### F11. Your own review
Which alerts you acted on, and what happened after, net of charges. Uses the trade-book upload that already exists.

## 4. Models
Each tier must beat the one below on the same walk-forward split, or it is not used.

| Tier | Model | Purpose |
|---|---|---|
| 0 | time-of-day profile; HAR on intraday ranges | the bar to beat |
| 1 | LightGBM quantile (one per frame), features: recent bars, slot, ATR, VWAP distance, market and sector bar, India VIX, results day | tested for range: beats the simple formula by about 2%, short of the 3% mark (section 9). Volume: not tested |
| 2 | small temporal network (dilated CNN or transformer over the last 128 bars), one shared model, heads for range quantiles, volume and direction | pools information across stocks |
| 3 | pre-trained from Hugging Face, zero-shot first, then fine-tuned | must justify its compute |

Pre-trained candidates:

| Model | What it is | Use here | Licence |
|---|---|---|---|
| [Kronos](https://huggingface.co/NeoQuasar/Kronos-small) mini 4.1M, small 24.7M, base 102M | trained on candlesticks (OHLCV) from 45+ exchanges; AAAI 2026 | first choice for F1, F2, F6 (its token embeddings) | MIT per model cards |
| [Chronos-2](https://huggingface.co/amazon/chronos-2) | general forecaster with quantiles and covariates | range quantiles | check the card |
| [TimesFM 2.5](https://huggingface.co/google/timesfm-2.5-200m-pytorch) | 200M general forecaster with quantile head | comparison | check the card |
| [Moirai 2.0](https://huggingface.co/Salesforce/moirai-2.0-R-small) | decoder-only, quantile loss | comparison | check the card; earlier Moirai was non-commercial |
| [TTM](https://huggingface.co/ibm-research/ttm-research-r2) | about 1M parameters, fast | on-device alternative | "research" variant: check |

Do not expect these to fix direction. This project already tried Chronos-bolt-small, zero-shot, on daily closes: AUC 0.48 at one day, 0.51 at five.
Compute: training and inference fit this Mac (PyTorch with Apple GPU) for tiers 0-2 and Kronos small; 500 stocks every 3 minutes with a 100M model may not.

## 5. How anything gets shipped
1. Write the rule before the run (windows, metric, pass mark), as `INTRADAY_RULE.md` requires.
2. Walk-forward with a purge; the 12-month holdout is opened once per family.
3. Metrics: pinball loss and coverage for ranges; Brier and calibration for probabilities; net-of-cost outcome for anything that hints at action.
4. Correct for the number of cells and models tried.
5. Ten sessions of live shadow running, ledger only, before any notification is sent.
A direction alert ships only if it passes 1 to 4 net of cost. On present evidence expect it not to.

## 6. What has to exist first
| Need | State | Blocker |
|---|---|---|
| Live bars with little delay | Yahoo only: unofficial, delayed, rate-limited | **the main one.** A 3m alert needs a broker feed (Upstox or Zerodha Kite API: your account and token) |
| 3m history | 1-minute public dataset used before; only 5m and 15m were kept | re-run `scripts/oneoff/backfill_research_bars.py` keeping 3m; disk has about 23 GB free |
| Current history | research set ends 2026-11 | append monthly from the live feed |
| 500 names | only 58 have multi-year intraday history; the rest about 60 days | mid and small caps cannot be validated yet |
| A machine that stays on during market hours | a laptop that sleeps or runs flat sends nothing | keep it plugged in, or use a small always-on machine |

## 7. Order of building
| Phase | Delivers | Done when |
|---|---|---|
| 1 | 3m bars rebuilt; tiers 0-1 for range and volume on all six frames; F1 range and volume; F8 | pass rule met on confirm |
| 2 | F10 alert engine with its ledger; F3, F5 | 10 shadow sessions graded |
| 3 | F4 level odds; F9 | calibration within band |
| 4 | tier 3 (Kronos first) and tier 2; F6; F2 | beats tier 1 or is dropped, result recorded |
| 5 | F7, F11 | used for a week |

## 8. Choices for you
1. Broker feed: which broker, or stay on delayed Yahoo (then no 3m alerts).
2. Stocks: the 50-58 with history, or a watchlist you choose.
3. Direction odds: shown beside the range as above (recommended), or hidden until they pass.
4. For you alone, or for others. Sending trading alerts to other people in India can require SEBI research analyst registration; SEBI has acted against
   unregistered signal sellers. I did not check the circulars themselves, so get advice before anyone else receives an alert.

## 9. First result (added after the draft, 2026-12-27)
Rule committed before the run: `docs/NEXT_RANGE_RULE.md`. Confirm window 2025, 58 names; the last 12 months not read. Pinball loss, lower is better.

| Frame | Time-of-day profile | Simple linear formula | LightGBM | LightGBM over the formula | Its 10-90 band held |
|---|---|---|---|---|---|
| 5m | 0.1340 | 0.1115 | 0.1088 | 2.4% | 79.6% |
| 15m | 0.1231 | 0.1038 | 0.1015 | 2.2% | 80.0% |
| 30m | 0.1190 | 0.1018 | 0.0995 | 2.3% | 80.1% |
| 1h | 0.1168 | 0.1015 | 0.0994 | 2.1% | 79.7% |
| 4h | 0.1148 | 0.1032 | 0.1032 | 0.0% | 77.2% |

- **No frame passes.** The gain over the formula is real from 5m to 1h but below 3%.
- The formula (this bar, the last 12, the same slot yesterday, each against usual) is 10% to 17% better than the time-of-day profile. That is the
  candidate for the range on the Next Candle card. Its own band coverage still has to be tested before it is shown.
- A pre-trained model (tier 3) now has a clear bar: beat the formula by 3%.

## Sources
- [Kronos model card](https://huggingface.co/NeoQuasar/Kronos-small) and [repository](https://github.com/shiyu-coder/Kronos)
- [TimesFM, Chronos-2 and Moirai comparison (arXiv 2512.07624)](https://arxiv.org/html/2512.07624v1)
- [SEBI order 1789032622](https://www.sebi.gov.in/sebi_data/attachdocs/sep-2026/ORDER_1789032622.pdf)
