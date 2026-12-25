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

- The stock page's "Saved forecasts (live record)" still lists pending forecasts while the switch is on. It is the record of
  what was said, but a reader could take the newest line for a current forecast. Needs an owner decision.
- `INFY,10,150` is still read as ₹10,150: it is also a correctly grouped amount.
- With `corporate_actions.json` missing or damaged the calendar and price notes show no ex-dates and do not say why.
- Meetings announced for a day after a holiday are not in the Nifty 500 brief: there is no holiday calendar.
- Nothing was tried against the question-answering page: it needs a local language model that was not running.

## Not covered

The intraday pages, the research reports under `reports/`, and documents under `docs/` were not checked against their data.
