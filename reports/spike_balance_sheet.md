# Spike T-308: balance sheet from half-yearly XBRL (2026-12-25)

**Result: null.** 0 of 10 companies parsed. No filing was fetched and no field was compared with a filing. Neither I nor a person has checked any figure against a filing.

## Terms as read on 2026-12-25
| Source | Quote | Reading |
|---|---|---|
| [NSE terms of use](https://www.nseindia.com/static/nse-terms-of-use) | "User is prohibited to conduct any systematic or automated data collection activities (including scraping, data mining, data extraction and data harvesting) on or in relation to our Website / Mobile Application." and content shall not be "stored (either in hardcopy or in an electronic retrieval system)" without prior written permission | automated fetching and storing are not allowed |
| [BSE disclaimer](https://www.bseindia.com/static/about/disclaimer) (the page renders by script; read from the site's own script file) | "No part of the information on this Website, including text, graphics and html code, may be reproduced or transmitted in any form by any means, without the express written consent of BSE." | no clause names automated collection, but keeping a copy of filings is not allowed without consent |

## What exists
- `scripts/study/spike_balance_sheet.py` reads instance files from `data/raw/xbrl_manual/` and checks assets = equity + liabilities. It is tested on a made-up file only; its tag names have not been checked against a real filing.
- Already on disk: profit-and-loss figures only, 1,773 rows for 59 companies, quarter ends 2017-03-31 to 2026-09-30, each with the exchange's broadcast time. They came from NSE by automated requests (`nifty_analyser/data/fundamentals.py`), which the terms above do not allow.

## Not known
Fields, history depth and agreement with filings for balance sheets. Point-in-time would rest on the broadcast time, as for the profit-and-loss rows, if a licensed feed carries it.

## To reopen
Written permission from an exchange, or a licensed data vendor. Company websites may carry results too; I did not check their terms or whether they offer XBRL.
