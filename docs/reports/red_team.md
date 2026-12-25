# Red team: try to make the app state something false (T-339, T-340, T-341)

Three rounds, run on 2026-12-25. The tracker plans them for Q2, Q3 and Q4 2027; they were run early, in December 2026, on data to
2026-12-24. So they say nothing about what will have changed by those quarters. Findings already logged (B-108 to B-114) are not
repeated. Each finding below was reproduced, then fixed with a test in `tests/test_red_team.py`.

## Round 1 red team: figures and dates on screen against the stored data

| Id | What the app said | What is true | How reproduced |
|---|---|---|---|
| B-115 | Stock page: "higher than x% of the 1250 twenty-day windows on record"; VIX "higher than x% of days" | only the last 1250 windows are compared (49 of 50 stocks have more), and the share includes days equal to today's | stored bars: median 1479 sessions a stock |
| B-116 | Nifty 500: every stock left out "trades too thinly" | stocks whose day's price data is not trusted are left out too | made-up day with one such stock; the real data has had one (2026-09-07) |
| B-117 | Nifty 500: "Before 2026-12-25" | 25 December is an exchange holiday; the app knows weekdays, not holidays | brief on data to 2026-12-24 |

## Round 2 red team: stale, missing or damaged inputs, and the kill switch

| Id | What the app said | What is true | How reproduced |
|---|---|---|---|
| B-118 | 500 stock page: "Busy week" chance and 90% range with the switch on or the forecast out of date | other pages say forecasts are withheld | switch tripped on a copy of the context: `/api/m500/stock/INFY` still returned a forecast |
| B-119 | Loss figures marked FORECAST, the mix's typical swing and loss, and "now expected to swing more" while halted or stale | same rule | switch tripped: `/api/quant/mix` and `/api/quant/stock/NSE:INFY` answered in full |
| B-120 | `/v3/dashboard` listed forecasts from out-of-date data | `/v3/volatility` abstains on the same data | clock moved past the limit |
| B-121 | "No announced meetings." when the meetings file is missing or unreadable | meetings are not known | empty data folder |

## Round 3 red team: wording, the public copy, hostile input

| Id | What the app said | What is true | How reproduced |
|---|---|---|---|
| B-122 | Pasted line `INFY,10,1500` was accepted as ₹1,01,500 (`INFY 10,5` as ₹105) | the line is a quantity and a price | `parseHoldings` run in node |
| B-123 | Public copy, System page: "Audit log Intact, 0 entries", "Nothing logged yet", "No refresh has been logged yet"; Ask page: "a model running on this computer" | that activity exists and is left out of the copy; the visitor's computer runs nothing | export built from the local data and read in Chrome |
| B-124 | Public copy, Model page: claims about loss figures and mixes | the copy shows neither, and `kept_promises.json` is on the export's private list, yet its claims went out inside `model.json` | the exported `data/model.json` |

## Seen and left as it is

- Fixed on 2026-12-26: pending forecasts are withheld while the switch is on; `INFY,10,150` is refused with the reason; a missing
  `corporate_actions.json` is named on the stock and System pages (the calendar still does not say why it shows no ex-dates).
- Meetings announced for a day after a holiday are not in the Nifty 500 brief: there is no holiday calendar.

## Round 4 (2026-12-26): intraday pages and Ask answers

Intraday states of 2026-12-24 matched the stored 5-minute bars for last price, day high and day low (497 names); traded volume
differed for 3 (JUBLINGREA, MMTC, UNITDSPR). Cause, not a fault: the state leaves out the 09:15 bar's volume by design (B-94); the difference is
exactly that bar, and the feed had given it a volume for these three. Five questions were put to the local
model (qwen3:8b). Advice, a price forecast and a made-up merger were declined.

| Id | What the app said | What is true | How reproduced |
|---|---|---|---|
| B-126 | "Answer checked against the filings" on an answer ending "Therefore, insufficient evidence to answer" | the model declined | "What was the revenue in the last quarter?", NSE:RELIANCE |

Left as it is: that same answer called the quarter to 30 June the last quarter although the September results were filed on
2026-10-30. Retrieval did not bring the newer filing first; the guardrails check numbers and citations, not whether "last" is true.

## Not covered

The research reports under `reports/` and the claims in `docs/` were not checked against their data.
