# Brainstorm ledger (2026-12-25)
Owns: the idea space and each idea's verdict. Goals: [../goals.md](../goals.md) · order: [../PLAN.md](../PLAN.md) · design: [../blueprint.md](../blueprint.md) §17, §18 · tasks: [../TRACKER.md](../TRACKER.md).
Score = value .35 + evidence feasibility .25 + data available .20 + ease .20, each 1–5 `[A]` judgement. Verdict: Q1–Q4 of 2027 · TEST (spike first) · PARK · REJ. A score never overrides a failed test or a legal limit.

196 ideas; counts below cover the first 183, round 2 is at the end. Q1 51 · Q2 47 · Q3 33 · Q4 4 · TEST 15 · PARK 15 · REJ 18.

## A. User jobs and moments
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-001 | Evening brief: what changed in my holdings' risk since yesterday | 5 5 4 4 | 4.60 | Q2 | M30 |
| BI-002 | Morning brief: results, meetings and gaps that touch my holdings | 4 4 4 4 | 4.00 | Q2 | M31 |
| BI-003 | "Why did my mix fall today": market, sector, own split per holding | 5 5 5 4 | 4.80 | Q2 | M30 |
| BI-004 | Pre-trade check: how the mix changes if I add X rupees of a stock | 5 4 4 3 | 4.15 | Q2 | M30 |
| BI-005 | Trim check: risk removed per rupee sold, holding by holding | 4 4 5 4 | 4.20 | Q2 | M30 |
| BI-006 | Before results: this stock's past results-day moves with n | 4 4 5 4 | 4.20 | Q2 | M31 |
| BI-007 | After a big fall: how often a move this size happened before | 4 4 5 4 | 4.20 | Q1 | M21 |
| BI-008 | Holiday or long weekend: events inside the gap | 3 4 5 4 | 3.85 | Q3 | M31 |
| BI-009 | Weekly review page: what was forecast, what happened | 5 5 4 4 | 4.60 | Q2 | M28 |
| BI-010 | Monthly one-page PDF of mix risk and events | 3 4 5 4 | 3.85 | Q3 | M32 |
| BI-011 | First-run walk-through on the user's own holdings | 4 3 5 4 | 3.95 | Q2 | M30 |
| BI-012 | Watchlist alert when a measure crosses the user's own threshold | 4 3 4 3 | 3.55 | Q3 | M31 |
| BI-013 | Compare two mixes side by side (current vs proposed) | 4 4 4 3 | 3.80 | Q3 | M30 |
| BI-014 | Save named scenarios and replay them later | 2 3 5 4 | 3.25 | PARK | no demand seen |
| BI-015 | "What should I buy" | 5 1 1 1 | 2.40 | REJ | no tested edge; advice risk (D-001, R-18) |

## B. Personas beyond the owner
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-016 | Long-term investor: drawdown and concentration first, hides intraday | 4 4 4 4 | 4.00 | Q2 | view preset, M30 |
| BI-017 | Active trader: range, time of day, costs | 4 4 4 3 | 3.80 | Q3 | M35 |
| BI-018 | Learner: every number explained with an example from their own data | 4 3 5 4 | 3.95 | Q3 | M32 |
| BI-019 | Family member reading a printed summary | 3 3 5 3 | 3.40 | Q3 | print view, M32 |
| BI-020 | Adviser or analyst using it for clients | 3 2 3 2 | 2.55 | REJ | needs registration and multi-user; K-3, R-09 |
| BI-021 | Public visitor of the snapshot | 2 3 5 3 | 3.05 | PARK | D-010: Nifty 50 only, no change in 2027 without legal note |
| BI-022 | Developer reusing the engine as a library | 2 3 4 2 | 2.65 | PARK | no user; adds API promise |

## C. Loss and tail measures
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-023 | 1-day and 5-day VaR and expected shortfall per stock | 5 4 4 3 | 4.15 | Q1 | M22 |
| BI-024 | Mix VaR and ES with the same method | 5 4 4 3 | 4.15 | Q2 | M30 |
| BI-025 | Year-by-year and per-stock breach table shown with the figure | 5 5 5 4 | 4.80 | Q2 | R-32 |
| BI-026 | Joint VaR/ES scoring (Fissler-Ziegel) to choose methods | 3 4 4 3 | 3.45 | Q1 | M22; ES alone is not elicitable |
| BI-027 | Date-clustered breach test across stocks | 5 5 5 3 | 4.60 | Q1 | probe: up to 91% of names breach together |
| BI-028 | Filtered historical simulation on the existing volatility forecast | 5 4 4 3 | 4.15 | Q1 | M22 candidate |
| BI-029 | Level calibration multiplier for mix volatility | 5 5 5 4 | 4.80 | Q1 | probe: std of standardised mix moves 1.25 |
| BI-030 | Extreme value (peaks over threshold) tail fit | 3 2 4 2 | 2.75 | TEST | only if M22 candidates fail on ES |
| BI-031 | Student-t or skewed-t residuals | 3 3 4 3 | 3.20 | Q1 | M22 candidate |
| BI-032 | Gap risk: overnight share of loss that no stop can avoid | 5 5 5 4 | 4.80 | Q1 | M21; open/prev close stored |
| BI-033 | Drawdown length and recovery time distribution | 4 4 5 4 | 4.20 | Q1 | M21 |
| BI-034 | Probability of an X percent fall within N days | 4 3 3 2 | 3.15 | TEST | overlapping windows; needs interval |
| BI-035 | Liquidity-adjusted VaR (square-root impact on exit) | 3 2 3 2 | 2.55 | PARK | impact coefficient never calibrated (no fills) |
| BI-036 | Circuit-limit days: exit may be impossible | 4 4 5 3 | 4.00 | Q3 | M33, matters mostly in small caps |
| BI-037 | Cash-flow-at-risk in rupees next to percent | 4 5 5 5 | 4.65 | Q1 | M24 |

## D. Market and factor sensitivity
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-038 | Beta with interval, shrunk | 4 4 5 3 | 4.00 | Q1 | M22; probe: next-quarter RMSE about 0.39 |
| BI-039 | Up-market and down-market beta | 4 3 5 3 | 3.75 | Q1 | M21 |
| BI-040 | Sector sensitivity net of market | 4 4 5 3 | 4.00 | Q1 | M21 |
| BI-041 | Rupee, crude, India VIX sensitivity per stock | 4 3 4 2 | 3.35 | TEST | show only if stable out of sample |
| BI-042 | Rate sensitivity (10-year yield) | 3 2 2 1 | 2.15 | PARK | no free point-in-time series held |
| BI-043 | FII flow sensitivity | 2 2 3 2 | 2.20 | REJ | DII history starts 2026-06; earlier ablation no gain |
| BI-044 | Shock scenarios: Nifty -3%, -5% | 5 3 5 3 | 4.10 | Q2 | M30, with residual band |
| BI-045 | Replay today's mix through 2008, March 2020, 2024-06-04 | 5 4 5 4 | 4.55 | Q2 | M30 |
| BI-046 | User-defined shock (sector -x%) | 3 3 4 3 | 3.20 | Q3 | M30 |
| BI-047 | Principal components of holdings: one-line "your mix is mostly one bet" | 4 4 5 3 | 4.00 | Q2 | M30 |
| BI-048 | Effective number of bets | 5 4 5 4 | 4.55 | Q2 | M30 |
| BI-049 | Correlation range over years, not one number | 4 5 5 4 | 4.45 | Q2 | probe: average 0.39 to 0.66 by year |
| BI-050 | Correlation in stress windows vs calm | 5 4 5 3 | 4.35 | Q2 | M30 |
| BI-051 | Hidden-overlap warning (banks plus NBFCs plus index) | 4 3 4 3 | 3.55 | Q3 | M30 |
| BI-052 | Fama-French style factor exposures for India | 3 2 2 2 | 2.35 | PARK | needs market cap and book value (M34 gate) |

## E. Volatility and forecasting
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-053 | Keep the frozen model and record until the 2027-03-31 verdict | 5 5 5 5 | 5.00 | Q1 | D-009 |
| BI-054 | Shadow challenger recorded beside the champion | 5 4 4 3 | 4.15 | Q4 | M36 |
| BI-055 | HAR with realised intraday variance once 12+ months exist | 4 3 3 2 | 3.15 | TEST | earlier round: no gain |
| BI-056 | Implied volatility feature retest with a year more data | 3 2 3 2 | 2.55 | Q4 | T-backlog item 7 |
| BI-057 | Retest 20-day model once forward dates suffice | 4 5 4 2 | 3.85 | Q4 | M36 |
| BI-058 | Adaptive range for the Nifty 50 model (95% held vs 90% target) | 5 5 5 4 | 4.80 | Q2 | R-28; after 03-31 |
| BI-059 | Forecast uncertainty shown as a band on the probability | 4 3 4 3 | 3.55 | TEST | bootstrap cost vs value |
| BI-060 | Volatility term structure 1, 5, 20 days on one line | 4 4 4 4 | 4.00 | Q2 | M24 |
| BI-061 | "How unusual" across 500 names | 4 4 5 4 | 4.20 | Q3 | M33 |
| BI-062 | Regime label (calm, busy, stress) from breadth and VIX | 3 3 4 3 | 3.20 | TEST | earlier GMM: no gain; descriptive only |
| BI-063 | Foundation time-series model again | 2 2 4 2 | 2.40 | REJ | tested zero-shot, below ours |
| BI-064 | LLM forecasts direction | 2 1 4 1 | 1.95 | REJ | 52%, chance |
| BI-065 | Deep sequence model on minute data | 2 2 2 2 | 2.00 | REJ | data too short; no gain measured |
| BI-066 | News sentiment for direction | 2 1 4 1 | 1.95 | REJ | FinBERT at chance |
| BI-067 | Direction or ranking signals again | 3 1 3 2 | 2.30 | REJ | rank study: all confirm cells negative |

## F. Events and filings
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-068 | One calendar: meetings, ex-dates, results, index changes | 5 4 5 4 | 4.55 | Q2 | M31 |
| BI-069 | Past move around each event type per stock with n | 4 4 4 3 | 3.80 | Q2 | M31 |
| BI-070 | Filing type tags on stock page from the existing classifier (99.5% on accepted) | 4 5 5 4 | 4.45 | Q2 | M31 |
| BI-071 | "New since your last visit" filings for holdings | 4 4 5 4 | 4.20 | Q2 | M31 |
| BI-072 | Plain summary of results filing with numbers checked | 4 3 3 2 | 3.15 | Q3 | M31; guardrails exist |
| BI-073 | Year-on-year change table per company from filings | 4 5 5 4 | 4.45 | Q1 | M21 |
| BI-074 | Auditor change, resignation, pledge, rating action flags | 5 3 3 3 | 3.70 | TEST | classifier labels must be measured first |
| BI-075 | Promoter pledge and shareholding pattern trend | 5 4 2 3 | 3.75 | TEST | new source; M34 spike |
| BI-076 | Bulk and block deals | 3 3 3 3 | 3.00 | PARK | context only, noisy |
| BI-077 | Insider trade disclosures | 4 3 2 3 | 3.15 | TEST | new source; M34 spike |
| BI-078 | Ex-dividend and split reminders with adjusted history note | 3 4 5 4 | 3.85 | Q2 | M31 |
| BI-079 | Index inclusion and exclusion announcements | 3 4 4 3 | 3.45 | Q3 | membership file exists |
| BI-080 | Ask: cite-checked answers over 500 names | 3 3 3 2 | 2.80 | PARK | 10x embedding work; disk |
| BI-081 | Human relevance labels for retrieval | 3 5 3 4 | 3.70 | Q3 | owner, 15 minutes, T-label |

## G. Fundamentals
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-082 | Trailing revenue, profit, margin, growth | 4 4 5 4 | 4.20 | Q1 | M21 |
| BI-083 | P/E with own 5-year range | 4 3 4 3 | 3.55 | Q1 | M21; price-only series |
| BI-084 | Dividend yield and payment history | 4 4 5 4 | 4.20 | Q1 | corporate actions file |
| BI-085 | Balance sheet from half-yearly XBRL (debt, equity, ROE) | 5 3 2 2 | 3.30 | TEST | M34 spike; DebtEquity tag unreliable |
| BI-086 | Share count for market cap and weights | 4 3 2 2 | 2.95 | TEST | M34 spike |
| BI-087 | Bank-specific: NPA, capital adequacy | 4 2 2 2 | 2.70 | TEST | after M34 |
| BI-088 | Cash flow statement | 4 2 2 2 | 2.70 | PARK | annual, parsing cost |
| BI-089 | Peer table within sector when n is at least 5 | 4 4 5 3 | 4.00 | Q2 | M24 |
| BI-090 | Analyst estimates and surprise | 4 1 1 1 | 2.05 | REJ | no licensed source |
| BI-091 | Fair value or DCF output | 4 2 1 1 | 2.30 | REJ | a price target; advice risk |

## H. User behaviour and learning
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-092 | Decision journal: user writes what they expect, the app grades it later | 5 5 5 4 | 4.80 | Q3 | M32; same ledger machinery |
| BI-093 | User's own calibration score over time | 4 5 4 3 | 4.05 | Q3 | M32 |
| BI-094 | Trade book import: cost share, hold time, trade frequency | 5 4 4 3 | 4.15 | Q3 | M32; pairs code exists |
| BI-095 | Over-trading note using the user's own numbers | 4 4 4 3 | 3.80 | Q3 | no advice wording |
| BI-096 | Concentration nudge worded as a fact | 4 4 5 4 | 4.20 | Q2 | M30 |
| BI-097 | Cost calculator per trade and per year of turnover | 4 5 5 4 | 4.45 | Q2 | M30; charges table dated |
| BI-098 | Break-even move before a trade | 4 4 5 4 | 4.20 | Q3 | exists for intraday |
| BI-099 | Position size from rupee risk (exists): add gap warning | 4 5 5 4 | 4.45 | Q2 | M30 |
| BI-100 | Cooling-off prompt after losses | 3 2 3 2 | 2.55 | REJ | paternalistic, not measured |
| BI-101 | Gamified streaks | 1 2 5 2 | 2.25 | REJ | encourages activity; SEBI shows activity loses |

## I. Product and interface
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-102 | Six-panel stock page with details collapsed | 5 4 5 4 | 4.55 | Q2 | M24 |
| BI-103 | Every number: tap for definition, n, as-of, track record | 5 5 5 3 | 4.60 | Q2 | core differentiator |
| BI-104 | One reliability mark per class, text not colour | 5 5 5 4 | 4.80 | Q2 | M24 |
| BI-105 | "What this does not tell you" line per measure | 5 5 5 5 | 5.00 | Q1 | registry, M21 |
| BI-106 | Global search by name, old ticker, sector | 3 4 5 5 | 4.05 | Q2 | exists for stocks; extend |
| BI-107 | Keyboard palette for measures | 2 3 5 3 | 3.05 | PARK | little value |
| BI-108 | Dense table mode for desktop | 3 4 5 3 | 3.65 | Q3 | M24 |
| BI-109 | CSV and JSON export of every panel | 4 5 5 5 | 4.65 | Q2 | M25 |
| BI-110 | Print stylesheet for mix report | 3 4 5 4 | 3.85 | Q3 | M32 |
| BI-111 | Native menu-bar status: did tonight's run succeed | 5 5 4 3 | 4.40 | Q1 | M27 notification |
| BI-112 | Phone access on home network | 3 3 3 2 | 2.80 | REJ | no login; R-09 |
| BI-113 | Hindi or regional language text | 3 3 3 3 | 3.00 | PARK | after wording stabilises |
| BI-114 | Charts with plain-text equivalent | 4 5 5 4 | 4.45 | Q2 | M25 |
| BI-115 | Dark and light contrast kept tested | 3 5 5 5 | 4.30 | Q2 | existing tests |

## J. Data quality and sources
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-116 | Second price source for Nifty 50: NSE daily file check every evening | 5 5 5 3 | 4.60 | Q1 | M27; vendor breaks B-43 B-44 B-47 B-68 |
| BI-117 | Quarantine list visible to the user with reason | 4 5 5 4 | 4.45 | Q1 | M27 |
| BI-118 | Data contract per source: columns, ranges, freshness, row floor | 5 5 5 3 | 4.60 | Q1 | M27 |
| BI-119 | Daily anomaly report (moves, zero volume, duplicates, gaps) | 5 5 5 4 | 4.80 | Q1 | M27 |
| BI-120 | Restatement detector for fundamentals each quarter | 4 4 5 3 | 4.00 | Q3 | scripts exist |
| BI-121 | Total-return vs price-return label everywhere | 5 5 5 4 | 4.80 | Q1 | 50 is dividend-adjusted, 500 is not |
| BI-122 | TATAMOTORS to TMPV rename (B-79) | 3 5 5 3 | 3.90 | Q1 | M27 |
| BI-123 | Lineage: each shown value lists file, row range, code version | 5 4 4 2 | 3.95 | Q2 | M25 |
| BI-124 | Snapshot raw inputs per forecast date for exact replay | 5 5 4 3 | 4.40 | Q1 | M28; size-bounded |
| BI-125 | Licensed data feed | 4 4 3 2 | 3.40 | PARK | budget zero; needed before any sharing |
| BI-126 | Broker API for intraday depth | 3 4 3 2 | 3.05 | Q3 | owner decision T-160 |

## K. Reliability and operations
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-127 | Wake the Mac for the run (pmset schedule) | 5 5 5 4 | 4.80 | Q1 | D-017 revisit; owner sudo |
| BI-128 | Run on a small always-on machine | 5 5 3 3 | 4.20 | TEST | cost; decide 03-31 if under 95% |
| BI-129 | Run in a cloud runner | 3 4 3 2 | 3.05 | PARK | data leaves; D-014 |
| BI-130 | Retry only failed steps later the same evening | 5 5 5 3 | 4.60 | Q1 | M27 |
| BI-131 | Catch-up run at login if yesterday is missing | 5 5 5 4 | 4.80 | Q1 | M27 |
| BI-132 | Notification on failure or missed day | 5 5 5 5 | 5.00 | Q1 | T-216 exists |
| BI-133 | Disk guard: refuse to start below a floor, list largest files | 5 5 5 5 | 5.00 | Q1 | 12 GB free now |
| BI-134 | Remove unused experiment indexes (owner approval) | 3 5 5 5 | 4.30 | Q1 | bge-m3 and qwen3 indexes, about 250 MB |
| BI-135 | Restore drill on a second machine each quarter | 4 5 5 4 | 4.45 | Q1 | T-218 |
| BI-136 | Encrypt the off-machine ledger copy | 3 4 5 3 | 3.65 | Q3 | M39 |
| BI-137 | Publish guard kept; publish from a clean worktree | 3 4 5 3 | 3.65 | Q2 | D-016 revisit |
| BI-138 | Pinned lock file and Python version check | 4 5 5 4 | 4.45 | Q1 | M39 |
| BI-139 | One-command health check | 4 5 5 4 | 4.45 | Q1 | M27 |

## L. Evidence and trust (the moat)
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-140 | Kept-promise scoreboard: each claim type vs its stated tolerance | 5 5 5 3 | 4.60 | Q1 | north star, M28 |
| BI-141 | Public method page listing rejected ideas | 4 5 5 5 | 4.65 | Q2 | model page exists |
| BI-142 | Rule-before-run files hashed into each report | 4 5 5 4 | 4.45 | Q1 | M28 |
| BI-143 | Experiment register with trial count for multiple testing | 5 5 5 3 | 4.60 | Q1 | a year of studies raises false finds |
| BI-144 | Anchor ledger hashes in a public commit | 4 4 5 3 | 4.00 | Q2 | anchor exists for publish |
| BI-145 | Independent recompute of every shown figure | 5 5 4 3 | 4.40 | Q1 | KR9.4 |
| BI-146 | Red-team week each quarter: try to make the app say something false | 5 5 5 3 | 4.60 | Q1 | quarterly |
| BI-147 | Synthetic-data tests with known answers for every estimator | 5 5 5 4 | 4.80 | Q1 | M22 |
| BI-148 | Show when a model is outside what it was tested on | 5 4 4 3 | 4.15 | Q2 | new listing, short history |
| BI-149 | Error budget: pull a figure automatically when its breach rate leaves bounds | 5 5 4 3 | 4.40 | Q3 | K-14 |

## M. Market, alternatives, distribution
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-150 | Screeners (Screener, Trendlyne, Tickertape, StockEdge): do not compete on filters | 3 5 5 5 | 4.30 | Q1 | non-goal |
| BI-151 | Wedge: per-number reliability and a forward record | 5 5 4 3 | 4.40 | Q1 | search found no platform stating it (unverified) |
| BI-152 | Portfolio risk for the Indian retail holder as the entry point | 5 4 4 3 | 4.15 | Q2 | M30 |
| BI-153 | Stay local and installable; no accounts | 4 5 5 5 | 4.65 | Q1 | D-025 |
| BI-154 | Package as a desktop app for a second user | 3 3 3 2 | 2.80 | Q4 | M37, after legal note |
| BI-155 | Open-source the evidence harness | 2 3 4 3 | 2.85 | PARK | licence is all-rights-reserved |
| BI-156 | Paid subscription | 2 2 2 2 | 2.00 | REJ | data licence and SEBI position unresolved |
| BI-157 | Newsletter of model calls | 2 1 4 1 | 1.95 | REJ | advice |

## N. Legal, privacy, ethics
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-158 | Written view from a qualified adviser before anyone else uses it | 5 5 5 3 | 4.60 | Q3 | M37; blogs are not SEBI text |
| BI-159 | Read and record Yahoo and NSE terms | 5 5 5 3 | 4.60 | Q1 | R-03 open since 2026-11 |
| BI-160 | Holdings sent by POST, never in URL or logs | 5 5 5 4 | 4.80 | Q2 | T-232 |
| BI-161 | Local data wipe button for journal and holdings | 3 4 5 4 | 3.85 | Q3 | M32 |
| BI-162 | Wording linter over every string, both tracks | 5 5 5 5 | 5.00 | Q1 | exists; extend |
| BI-163 | State loudly that a loss figure is not a cap | 5 5 5 5 | 5.00 | Q2 | R-30 |
| BI-164 | Age or experience gate | 2 2 5 1 | 2.40 | REJ | local single-user tool |

## O. Engineering upkeep
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-165 | Split ops/web.py (649 lines) by page | 3 4 5 4 | 3.85 | Q3 | M39 |
| BI-166 | Split web/app.js (743 lines) further | 3 4 5 4 | 3.85 | Q3 | M39 |
| BI-167 | Move tracker history out (T-219) | 3 5 5 5 | 4.30 | Q1 | M39 |
| BI-168 | Scripts folder: group by daily, study, one-off | 3 4 5 4 | 3.85 | Q3 | M39 |
| BI-169 | Browser automation smoke test | 4 5 4 3 | 4.05 | Q2 | M25 |
| BI-170 | Type checks on new quant modules | 3 5 4 4 | 3.90 | Q1 | M21 |
| BI-171 | Coverage measurement | 3 5 5 3 | 3.90 | Q3 | M39 |
| BI-172 | Performance budget for every new route | 4 5 5 4 | 4.45 | Q2 | M25 |
| BI-173 | Retire direction pipeline and /v3/analyse | 3 4 5 3 | 3.65 | TEST | decide at annual review, D-027 |

## P. Upside bets and cheapest tests
| ID | Idea | V E D F | Score | Verdict | Trace or reason |
|---|---|---|---|---|---|
| BI-174 | 10x: a personal risk record that proves itself (mix forecasts graded for a year) | 5 5 4 2 | 4.20 | Q2 | M30 ledger |
| BI-175 | 10x: decision journal that shows the user where they are overconfident | 5 4 4 3 | 4.15 | Q3 | M32 |
| BI-176 | Cheap test: print one mix report by hand before building screens | 5 5 5 5 | 5.00 | Q1 | M21 |
| BI-177 | Cheap test: owner keeps a two-week question diary | 5 5 5 5 | 5.00 | Q1 | M21 |
| BI-178 | Cheap test: show a second person the stock page mock | 4 5 5 4 | 4.45 | Q2 | M24 |
| BI-179 | Sector-level forecasts from stock forecasts | 3 3 4 2 | 3.00 | TEST | aggregation error unknown |
| BI-180 | Index-level (Nifty) range forecast | 4 4 4 3 | 3.80 | Q3 | M36; one series, slow to verify |
| BI-181 | Derivatives risk (options Greeks) | 3 2 2 1 | 2.15 | REJ | out of scope; SEBI loss data |
| BI-182 | Crypto, US stocks, mutual funds | 3 2 2 2 | 2.35 | REJ | new data and rules; dilutes |
| BI-183 | Mutual-fund overlap with direct holdings | 4 2 2 2 | 2.70 | PARK | needs fund disclosures |

## Measured while brainstorming (2026-12-25, data to 2024-12-31 only; exploratory, not a verdict)
| Probe | Result | Decision it changes |
|---|---|---|
| 1-day 95% loss, 250-day historical simulation, 2022–2024 | breaches 5.4% pooled; 2024 alone 7.3% | a pooled 4–6% bar is passed by the baseline: judge by year and by stock (KR9.2) |
| Filtered simulation on EWMA volatility | 5.2% pooled, 2020 5.7%, pinball loss 1.5% lower | gain is small; may not clear its interval |
| Same, worst stock | 18% breaches on 22 observations (JIOFIN) | per-stock verdicts need ≥250 observations |
| Clustering | on the worst date 91% of stocks breached (98% from 2009) | mix risk first; intervals by whole dates |
| Beta, next quarter | squared error 0.157 raw, 0.152 shrunk, 0.251 assuming 1 | show an interval; shocks carry a wide band (K-11) |
| Mix volatility, 2014–2024 proxy | EWMA correlation QLIKE 0.255 vs 0.276 for 250-day; Ledoit–Wolf 0.291; standardised moves 1.24–1.30 for all | level calibration matters more than the correlation method |
| Average correlation to the pool | 0.39 to 0.66 across years | show a range |
| Evening refresh, 72 runs | 50 ok; p50 4 min, p95 136 min; India VIX failed 12, prices 9 | reliability before features (D-023) |
| Trailing four-quarter EPS | clean for 50 of 50 today | the insurer-staleness caveat was wrong and is removed |
Limits: proxy volatility (EWMA, not the live forecaster), equal-weight pool as the market, pre-2021 rows are today's members.

**Correction, 2026-12-25 (B-103):** the loss rows above were computed before stray sessions were removed, so their year and worst-date figures are unreliable. Use `reports/var_study.json`.

## Pre-mortem: it is 2027-12-31 and this failed
| Why it died | Early sign | Counter |
|---|---|---|
| the record has holes; no verdict possible | timely dates under 90% in any month | M27, K-2 |
| one wrong number on screen; owner stops trusting it | recompute or anomaly mismatch | KR9.4, contracts, error budget |
| too many numbers; nothing gets opened | fewer than 1 session a week | K-12, six questions, collapsed detail |
| loss figures breached in the first bad month | breach rate over 8% in 20 sessions | worst-window display, K-14 |
| Yahoo stops and no second source | two failed days | NSE daily-file path (D-026) |
| owner time runs out | actions waiting over 14 days | owner queue capped at 3 |
| a year of studies finds luck | trial count rising, forward results flat | experiment register, one holdout each |
| shared with others, then a legal problem | a request to share | R-09 gate in M37 |
| disk fills or the Mac fails | free space under 5 GB | disk guard, restore drill |
| plan outruns capacity | two milestones slip over 20% | quarterly re-baseline |

## Inversion: how to make it useless, therefore never do
Show a score without a track record · hide the n · colour a stock green or red · update a threshold after seeing results · drop a failed forecast from the record · add a feature while the evening run is failing · publish holdings-derived output · let a language model produce a number.

## Second-order effects
A loss figure invites position sizing up to it → show the worst window beside it. A forward scoreboard invites tuning to it → rules frozen per period. A journal invites hindsight edits → append-only. More stocks mean more extreme rows seen → multiple-comparison note on screens. Alerts raise trading frequency → no price-move alerts, only risk and event ones.

## Ten assumptions to falsify first
| # | Assumption | Cheapest test | By |
|---|---|---|---|
| 1 | the Mac can record every trading day | 20 sessions with wake schedule | 01-29 |
| 2 | the owner will use a mix view weekly | two-week question diary | 01-22 |
| 3 | a tested method beats historical simulation | M22 on confirm | 02-12 |
| 4 | mix risk level can be calibrated | probe repeated with live forecasts | 02-05 |
| 5 | beta is precise enough for shocks | interval widths | 01-29 |
| 6 | Yahoo stays usable | nightly NSE cross-check count | 03-31 |
| 7 | half-yearly filings yield a balance sheet | parse 10 companies | 07-31 |
| 8 | a second person reads the panels correctly | one mock session | 03-26 |
| 9 | intraday E3 exists at 12 months | T-207 rerun on Yahoo bars | 10-15 |
| 10 | the data may be used as it is | read terms, written advice | 09-30 |

## Round 2: attacking the plan (2026-12-25)
| ID | Idea | Verdict | Trace or reason |
|---|---|---|---|
| BI-184 | State each rule's chance of a false pass and false fail | Q1 | T-346 |
| BI-185 | 100 fixed shadow mixes so mix claims collect evidence faster | Q2 | T-347 |
| BI-186 | Acceptance band instead of a fixed target range | Q1 | D-028 |
| BI-187 | Show the band beside each kept or broken claim | Q1 | part of T-257 |
| BI-188 | Sequential test that may stop early with error control | TEST | only if the owner wants verdicts before year end |
| BI-189 | Judge the frozen model on a second score (Brier against base rate), reported not gated | Q1 | needs no rule change |
| BI-190 | AUC split into within-date and between-date parts | Q1 | within T-256; explains why short windows read lower |
| BI-191 | Within-date ranking accuracy as the claim users see | TEST | must be written before 03-31 results are read, never swapped after |
| BI-192 | Minimum-year plan if only a quarter of the hours appear | Q1 | PLAN capacity cases |
| BI-193 | Exchange surveillance lists as a flag on small caps | TEST | T-348 |
| BI-194 | F&O ban and price-band status on the stock page | PARK | no file location found on 2026-12-25 |
| BI-195 | Verdict pre-mortem: write what each outcome will trigger before reading it | Q1 | part of T-266 |
| BI-196 | Keep a frozen copy of each rule's odds with the rule | Q1 | T-346 |

Found: several targets could not be judged with a year of data (table in [../goals.md](../goals.md)); 118 tasks lacked a check command; the Q1 weeks had missed seven tasks.
