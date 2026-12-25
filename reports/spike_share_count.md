# Spike T-309: share count and market cap (2026-12-25)

**Result: no point-in-time share count source (null). A permitted, coarse market-cap source exists: AMFI's half-year average list.**

## Fetched
Two Excel files from AMFI, held in memory and not saved; the [list page](https://www.amfiindia.com/otherdata/categorisation-of-stocks) shows 18 half-years, July 2017 to June 2026 (only the first and last were read).

| Period | ISINs | Current Nifty 500 names found | Server Last-Modified |
|---|---|---|---|
| Jul-Dec 2017 | 4,991 | 292 of 500 | 2025-08-19 |
| Jan-Jun 2026 | 5,427 | 498 of 500 | 2026-07-07 |

Fields: company, ISIN, BSE/NSE/MSEI symbol, six-month average market cap per exchange and across exchanges (Rs crore), large/mid/small category. **No share count.** The 2017 gap (292 of 500) is names not listed then or with a changed ISIN; I did not separate the two.

## Point in time
The value is a six-month average, not a market cap on a date. I did not find a publication date inside the files. Last-Modified for 2017 is a re-upload date, so it cannot date old releases. Treat a list as known no earlier than the date it is first fetched or documented.

## Terms: [AMFI terms of use](https://www.amfiindia.com/terms-of-use)
- "for your personal and non-commercial use only"
- "You shall not store electronically any significant portion of any part of the Site."
- "You may not publicly perform, publicly display, transmit, publish, participate in the sale or transfer of, modify, or create derivative works based on anything available through the Site, in whole or in part."

I found no clause on automated access. Local personal use of a small extract looks permitted; showing it on the public copy does not. This is my reading, not legal advice.

## Share count: other routes
| Route | Finding |
|---|---|
| Yahoo (yfinance) | not fetched. [Yahoo terms](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html), updated 2026-12-11, bar collecting data "using any automated means" without "express, prior permission" |
| Exchange filings (XBRL, shareholding pattern) | not fetched: see [spike_balance_sheet.md](spike_balance_sheet.md) |
| Local profit / EPS (no new request) | an estimate, not a source: over 1,628 quarter-on-quarter changes the median move is 0.47%, but 16.4% move more than 5% (splits, bonuses, minority interest, rounding; not separated) |

The existing price feed is yfinance, so the Yahoo clause reaches beyond this spike (R-19, R-03).
