# Licensed sources of NSE/BSE data (read 2026-12-26)

For a personal local app and a small public page. Prices exclude taxes. Not legal advice; the owner has not read these terms.
"Search summary" means only a search engine's summary of the page was read; verify before relying on it. "Not read" means unknown.

## NSE and BSE

| Product | Price | Redistribution | History | Source |
|---|---|---|---|---|
| NSE End of Day data | INR 1,00,000 a year for Capital Market, same for F&O, per medium (website and app count separately) | Licensed per display medium. Vendors need written consent to pass it to clients | not stated | [EOD tariff](https://nsearchives.nseindia.com//web/mediaattachment/2026-04/Download_End_of_the_Day_Data_Tariff_20260424120810.pdf), [domestic price list from 2026-04-01](https://nsearchives.nseindia.com//web/mediaattachment/2026-03/NSE_Pricing_file_-_Domestic_clients_20260309171343.pdf) |
| NSE EOD Corporate Data (filings) | INR 5,00,000 a year per site | display rights not stated in the price list | not stated | same price list |
| NSE Historical Trade Data | INR 1,10,000 a year per site for Capital Market, same for F&O | not stated | not stated | same price list |
| NSE Historical Order and Trade Data | INR 12,50,000 a year, single site | not stated | not stated | same price list |
| NSE real-time snapshot, free-to-user website | INR 29,20,000 a year for Capital Market (not end of day; for scale) | that website only | none | same price list |
| BSE corporate data and EOD history | quote only (none found) | not read | price and volume since 1990 (search summary) | [BSE market data products](https://www.bseindia.com/market_data_products.html?flag=eod) |
| BSE real-time feed, open website or app | INR 8,00,000 a year, Level 1 (from 2024-10-01; the sheet read covers equity and derivatives, live data) | licensed display | none | [BSE tariff](https://bseindia.com/downloads1/Information_Products_Pricing_Sheet_Equity_October_1_2024.pdf) |

Downloading from the NSE website is not a licence: its terms bar automated collection and display without written permission
(quoted in [SECURITY.md](../SECURITY.md), read 2026-12-25; a re-read today timed out).

## Broker APIs (need the owner's own account) and vendors

| Source | Price | Redistribution | History | Source link |
|---|---|---|---|---|
| Zerodha Kite Connect | INR 500 a month per app (the free Personal plan has no market data) | not allowed (search summary; the terms page returned 403) | candles; depth not read | [charges](https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/what-are-the-charges-for-kite-apis), [terms](https://kite.trade/terms) |
| Upstox API | not read | private use and local storage allowed; sharing with third parties prohibited (search summary) | monthly candles from January 2000; intraday depth not confirmed (search summary) | [usage policy](https://upstox.com/developer/api-documentation/api-usage-policy) |
| DhanHQ data API | not read | terms not read | 1/5/15/25/60-minute for 5 years; daily from listing | [history depth](https://dhan.co/support/platforms/dhanhq-api/what-timeframe-data-is-available-through-dhan-s-historical-data-apis/) |
| TrueData, Global Datafeeds (on NSE's real-time vendor list) | quote only (no current price confirmed) | feeds to clients need NSE's written consent | not confirmed | [NSE vendor list](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/List_of_Authoized_Vendors.pdf) (search summary) |
| EODHD | personal plans advertised from USD 19.99; commercial is custom (search summary) | personal plan excludes anything others use; whether NSE permits EODHD's supply was not established | not confirmed for India | [personal and commercial use](https://eodhd.com/financial-apis/commercial-vs-personal-license-use) |

## Recommendation

- **Local app:** use one broker API under the owner's own account (Upstox if its policy reads as summarised; Dhan for 5 years of
  intraday, after reading its terms; Kite if a Zerodha account is already in use). This covers prices, not filings.
- **Public page:** none of the broker or personal plans permits it. Without an NSE licence (end of day: INR 1,00,000 per segment per
  medium; filings: INR 5,00,000), publish no price series or filing text: keep only the project's own aggregate results, and ask
  marketdata@nse.co.in whether derived figures need a licence. Nobody has been contacted.
