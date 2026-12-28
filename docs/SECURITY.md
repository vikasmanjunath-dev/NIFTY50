# Security and privacy

## Intended use
The server is for one person on their own computer: it listens on `127.0.0.1` and **has no login**; do not expose it to a network.
Separately, a **public read-only snapshot** is hosted at https://nifty-tremor.vercel.app (`scripts/export_static.py`). Everything in that export is visible to anyone.
Hosted copy, checked with `curl -I` on 2026-12-14: Content-Security-Policy (same as local, no framing), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-cache`, and HSTS added by Vercel.

## Protections in place
| Risk | Protection |
|---|---|
| Another website reaching the local server by DNS rebinding | foreign `Host` names are rejected |
| Another website writing through the local server (refresh, limits, wipe, open count) | requires a custom header and matching origin |
| Holdings sent for portfolio risk | POST body only, with the app header; no GET route, so amounts are never in a URL or the access log (`ops/web.py`) |
| Uploaded holdings or trade-book files | read in memory and not stored (`/api/holdings/parse`, `/api/tradebook`) |
| Hostile text inside company filings | inserted with `textContent` only; non-HTTPS links dropped; language-model answers pass guardrails |
| Holdings or a trade book sent to a desk card | POST body only, with the app header; the server drops both from a GET query; nothing is written (`ops/desk_api.py`) |
| Spreadsheet formula injection from CSV export | text cells beginning with `= + - @` are neutralised |
| Injected or foreign scripts; framing | Content-Security-Policy, no-sniff, no-referrer on the web app |
| Whole-ledger rewrite | each publish includes `data/anchor.json` (last sequence and hash of each ledger) |
| Edited history | audit log and forecast ledgers are hash-chained |
| A hostile restore file | only well-formed ids and positive amounts are kept |

## Known limits
- Anyone with access to this computer's user account can read and change everything.
- A hash chain shows edits, but someone could rewrite the whole file; keep off-machine backups.
- The admin kill switch needs `STM_ADMIN_TOKEN`; keep the token out of the repository.

## Data
Watchlist and holdings stay in the browser; holdings are sent only to the local server to compute risk.
Downloads come from Yahoo Finance, NSE and Hugging Face; none sends personal information. The repository is public, so never commit keys or personal data.

## Source terms (T-326, read 2026-12-25)
**Who read them:** a coding agent fetched and read the public pages below on 2026-12-25. **The owner has NOT personally read them.** This is a summary, not legal advice; no adviser has given a view (T-327). Terms change: open the links before relying on a quote.

| Source | What the text says (quoted) |
|---|---|
| [Yahoo Terms of Service](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html), "Last updated: 11 December 2026" | no-one may "access or collect data, or attempt to access or collect data, from our Services using any automated means, devices, programs, algorithms or methodologies [...] for any purpose without our express, prior permission." |
| same | "Unless you have explicit written permission, you must not reproduce, modify, rent, lease, sell, trade, distribute, transmit, broadcast, publicly perform, create derivative works based on, or exploit for any commercial purposes, any portion or use of, or access to, the Services" |
| same | no use of data "to create any database, archive, mobile application, data feed, widget or any other aggregated data source that competes with or constitutes a material substitute for the Services" |
| [Yahoo Help: exchanges and data providers](https://help.yahoo.com/kb/SLN2310.html) (names ICE Data Services as provider for NSE) | "You must not redistribute information displayed on or provided by Yahoo Finance." |
| [NSE Terms of Use](https://www.nseindia.com/nse-terms-of-use) (no date shown) | content "shall not be copied, modified, reverse engineer, reproduced, uploaded, transmitted, posted, stored (either in hardcopy or in an electronic retrieval system), adapted, altered, translated, disseminated, distributed, displayed, performed, broadcasted, published, hyperlinked, sold, marketed, licensed, rented, leased or distributed in any form, without prior written permission of NSE." |
| same | "User is prohibited to conduct any systematic or automated data collection activities (including scraping, data mining, data extraction and data harvesting) on or in relation to our Website / Mobile Application." |
| [NSE Data Usage and Data Sharing Policy](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/NSE_Data_Sharing%26Usage_Policy.pdf) | "NSE is the sole owner of the Market Data"; its redistribution clause (7.3) addresses members and subscribers, and its definition of Market Data includes "end of day data, historical data" |

### What this means for this project (the reader's interpretation, not legal advice)
| Use | Reading |
|---|---|
| public snapshot: daily price series, filing text, figures filed with NSE | on the text, **not permitted** without written permission. This is what K-3 covers (take down within 7 days) |
| public snapshot: our own forecasts computed from these prices | unclear; "create derivative works" (Yahoo) may reach them. Ask an adviser |
| daily automated download for local use (Yahoo through yfinance, NSE files and endpoints) | on the text, **not permitted** either, local or not. D-011's "personal and local use" does not create a permission |
| NSE files offered for download | the NSE terms treat downloadable content differently for aggregating and copying; this does not lift the ban on automated collection |
| anything found that grants permission | none |

Not read: the terms of Hugging Face datasets, of niftyindices.com, or of any broker feed.
