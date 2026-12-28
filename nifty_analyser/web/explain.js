// What record stands behind each shown measure (T-292). Every registry id is listed, so a new measure cannot ship without one.
const FACT = "A measured past figure: there is no forecast to grade.";
export const TRACK = {
  vol_20d: FACT,
  vol_66d: FACT,
  vol_percentile: FACT,
  drawdown: FACT,
  max_drawdown: FACT,
  worst_day: FACT,
  worst_20d: FACT,
  return_1m: FACT,
  return_3m: FACT,
  return_6m: FACT,
  return_12m: FACT,
  from_high: FACT,
  from_low: FACT,
  vs_50d: FACT,
  vs_200d: FACT,
  traded_value: FACT,
  relative_volume: FACT,
  var95_1d: "Held-back test, 2025-12-16 to 2026-12-24: passed 6.2% of the time against 5% aimed. Live record on the Model page.",
  var95_5d: "Held-back test, 2025-12-16 to 2026-12-24: passed 6.9% of the time against 5% aimed. Live record on the Model page.",
  beta: "On held-back data its error was slightly below the plain estimate; the gain was too small to be sure of.",
  mix_swing: "On held-back data outcomes were 1.04 times this figure, against 1.23 times without the correction.",
  effective_bets: "A way of describing the holdings: nothing to grade.",
  event_move: "A count of past moves: nothing to grade.",
  replay: "Past prices applied to today's amounts: nothing to grade.",
  mix_loss: "Passed 4.4% of the time on 2025 data against 5% aimed. Not yet tested on held-back data.",
  mix500_swing: "One check on 2025 data passed for all, large, mid and small-cap mixes. Not yet tested on held-back data or scored forward.",
  mix500_loss: "Passed 6.8% of the time on 2025 data against 5% aimed (7.5% for small-cap mixes). Not yet tested on held-back data.",
  day_parts: "An after-the-fact split, not a forecast: nothing to grade.",
  overlap: "A count of past days: nothing to grade.",
  sector_shock: "Not graded. It assumes the past year's co-movement holds.",
  shock: "Not graded. It assumes the recent beta holds during a fall.",
  pe: "Matched an outside source on 18 of 18 figures checked in December 2026; the others are unchecked.",
  dividend_yield: "Built from NSE's list of dividends; not checked against an outside source.",
  margin: "From filed results; not graded.",
  revenue_yoy: "From filed results; not graded.",
  profit_yoy: "From filed results; not graded.",
};
export const trackRecord = (key) => TRACK[key] || "No record is kept for this figure.";

// The live record behind one claim from the saved-forecast scoreboard (kept_promises). No held-rate is quoted until enough dates are in.
export function promiseLine(promises, claim) {
  const c = (promises?.claims || []).find((x) => x.claim === claim);
  if (!c) return "No live record is kept for this figure.";
  const dates = `${c.n_dates} forecast date${c.n_dates === 1 ? "" : "s"}`;
  if (c.state === "not_yet" || c.observed == null || c.n_dates < c.dates_needed) return `Live record: ${dates} of the ${c.dates_needed} needed. Too early to judge.`;
  return `Live record: held ${(c.observed * 100).toFixed(0)}% over ${dates}; ${(c.promised * 100).toFixed(0)}% was the aim.`;
}
