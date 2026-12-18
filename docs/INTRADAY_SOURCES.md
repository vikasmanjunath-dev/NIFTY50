# Intraday data sources (T-159, probed 2026-12-18)

All probes below were run on this machine today unless marked `[A]` (read from a forum, search result or a source I did not open). Not legal advice; terms must be read from each provider's own page before use beyond personal, local analysis (D-014, R-19).

## Measured: Yahoo Finance through `yfinance` 1.4.0 `[F]`
| Interval | History served | Names returned (of 497) | Time to fetch all | Bars per session (full = 75 / 375 / 25) |
|---|---|---|---|---|
| 1m | last 7 sessions | 497 | ~25 s | 375 (median share 99.96%) |
| 5m | last 60 sessions | 497 | 22.7 s in chunks of 100 | 74.8 (median share 99.78%) |
| 15m | last 60 sessions | 497 | ~10 s | 25 (median share 99.93%) |
| 5m, 2 years | refused: "must be within the last 60 days" | 0 | | |
| 1h | 2 years | 15 of 15 tested | | 7 |
Stored now: `data/raw/intraday_bars/interval={1m,5m,15m}/YYYY-MM.parquet`, 64 MB, 2.2M five-minute rows (`scripts/fetch_intraday_yahoo.py`, `reports/intraday_quality.json`).

Quality findings:
- **Closing gap:** the 15:15, 15:20 and 15:25 five-minute slots are present on only 91%, 62% and 89% of name-days. Excluding the last 15 minutes, **482 of 497 names have ≥99.5% of expected 5-minute bars** (265 if the closing slots are counted). One outlier: ICICILIFE at 62.5% (likely a ticker change).
- **Thin names:** a missing 1-minute bar in an illiquid stock (HONAUT 54%, ABBOTINDIA 72%) usually means no trade that minute, not a download fault. Completeness must be judged against "traded or not", not against 375.
- **Volume fidelity:** summed intraday volume equals **95.3%** of the NSE daily volume (middle half of name-days 92.5–97.3%); daily high and low differ by about 3 bps, close by 0 bps, first-bar open by about 17 bps from the daily open. Rule for design: **compare Yahoo volume only with Yahoo volume** (relative volume against Yahoo's own profile), never with NSE daily volume.
- **No 3-minute interval** exists on Yahoo; 3-minute bars come from 1-minute data and so reach back 7 sessions only until the daily archive grows.
- **Growth trick:** run the fetch every session after the close. Rows merge on (symbol, time), so history grows by one session a day beyond Yahoo's window: about 60 sessions today, ~120 by mid-March, ~250 by the end of 2027 `[A]`.
- **Risk:** unofficial endpoint; Yahoo publishes no rate limit and users report "Too Many Requests" `[A]`. The yfinance project says the API is for personal use and to read Yahoo's terms. Our load is 5 chunk-requests per interval per day.

## Candidates
| Source | Coverage | History | Terms / access | Verdict |
|---|---|---|---|---|
| Yahoo via `yfinance` | 497/497 `[F]` | 1m 7d, 5m and 15m 60d, 1h 2y `[F]` | personal use only, unofficial; sources quote a no-scraper clause `[A]` | **default now**: no account needed |
| Fyers API, free Standard plan | all NSE equity `[A]` | 1 year of intraday, 100 days per request, 1m–240m; full history needs paid Prime; blocked for the day after 3 per-minute breaches [Fyers docs](https://fyers.in/api-docs/v3/getting-started/plans-and-limits/) | needs a Fyers account and token held by the owner | **best free depth upgrade**: 1 year of 1m/5m for 500 names |
| Upstox API v3 | all NSE equity | minutes and hours "from January 2022" [Upstox](https://upstox.com/developer/api-documentation/announcements/enhanced-historical-candle-data-apis-v3); users report 1-minute requests limited to 3–4 days and 50 requests a day `[A]` | account and token | candidate for 2022 onward; limits conflict, probe before trusting |
| Angel One SmartAPI | all NSE equity | 30 days of 1m per request in the docs, but 500 records per call in practice; 3 requests a second [Angel forum](https://smartapi.angelone.in/smartapi/forum/post/13093) `[A]` | free account | backup |
| Zerodha Kite Connect | all | 1m 60d, 5m 100d per call, 3 requests a second [Kite forum](https://kite.trade/forum/discussion/8899/rate-limit-of-kite-connect-historical-data-api-and-lookback) `[A]` | paid subscription `[A]` | skip unless already owned |
| Public minute dataset (already used) | 59 names | 2022-01-03 → 2026-11-13, MIT, monthly | open | research set for long-history pattern studies |
| Older minute archive, GitHub `ShabbirHasan1/NSE-Data` | Nifty 50 + Next 100, ~150 names | 2017 → 2020, 760 MB, GPL-3.0 on the repo (data licence unclear) | open | optional extra years for large caps; pre-2021 regime |
| Hugging Face `Tiru8055/NSE_top100_OHLC_1min_tf` | top 100 `[A]` | not verified; last update 2024-10; no licence stated | open | skip until range and licence are known |
| Hugging Face `IITKGP/Nifty500_companies_5_years_data` | 500 | daily only, MIT, updated 2026-06 | open | not intraday |
| TradingView or other charting sites | any | manual chart export only; terms bar automated use of data `[A]` | none for automation | **not used**: no automated pull |
| NSE or a paid vendor | all, tick level | full | paid licence `[A]` | only if the product ever leaves personal use |

## Decision effect
- **D-011 default is now Yahoo for live collection and accumulation**, with a free broker API (first choice Fyers Standard) added only for a deeper backfill. The owner's credential is no longer on the critical path.
- **A-12** (≥2 years of 5-minute bars for 500 names): false for Yahoo, possibly true for a broker API; the plan's long-history studies use the 59-name set (2022+) until the archive grows.
- Sources: [yfinance README](https://raw.githubusercontent.com/ranaroussi/yfinance/main/README.md), [Fyers docs](https://fyers.in/api-docs/v3/api/market-data/historical-data/), [Upstox docs](https://upstox.com/developer/api-documentation/v3/get-historical-candle-data), [ShabbirHasan1/NSE-Data](https://github.com/ShabbirHasan1/NSE-Data), [IITKGP dataset](https://huggingface.co/datasets/IITKGP/Nifty500_companies_5_years_data), [Tiru8055 dataset](https://huggingface.co/datasets/Tiru8055/NSE_top100_OHLC_1min_tf).
