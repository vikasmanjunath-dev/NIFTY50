// The guide (T-293): the six questions, each with what the figure means, what it cannot say, and the reader's own numbers where the app has them.
// Holdings stay in this browser; they go only to this computer's server, as on the Portfolio page. Text goes in with textContent (ui.js h).
import { pct, h, header, range } from "./ui.js";
import { quantMix, quantChanges } from "./quant.js";
import { holdings } from "./portfolio.js";
import { longTerm, setLongTerm, setFlag } from "./common.js";

export const QUESTIONS = [
  { key: "move", question: "How far can it move?",
    means: "The 9-in-10 price move is a range meant to hold the price change about 9 times in 10. Volatility is how much a price swings, whichever way.",
    not: "It does not say which way, and about 1 time in 10 the move is larger.", where: ["#/portfolio", "Portfolio, or any stock page"] },
  { key: "loss", question: "How much can I lose?",
    means: "The 1-in-20 loss is a fall that has been expected to be passed about once in twenty such periods. Past falls show today's amounts moved by earlier price changes.",
    not: "Neither is the most that can be lost.", where: ["#/portfolio", "Portfolio: Numbers on this mix"] },
  { key: "cause", question: "What moves it: the market, its sector or itself?",
    means: "The latest day's move split into the part that came with the Nifty, the part that came with the sector, and the rest.",
    not: "It is arithmetic on past co-movement. It does not say what caused the move.", where: ["#/portfolio", "Portfolio: Why the mix moved"] },
  { key: "unusual", question: "Is today unusual?",
    means: "A day is listed when a stock or the mix moved by much more than is usual for it, on the latest stored session.",
    not: "An unusual day does not say what happens next.", where: ["#/portfolio", "Portfolio: What changed"] },
  { key: "coming", question: "What is coming?",
    means: "Board meetings, results, ex-dates and index changes already announced.",
    not: "Dates can move, and an event says nothing about the direction of the price.", where: ["#/calendar", "Calendar"] },
  { key: "together", question: "What do my holdings do together?",
    means: "Effective number of bets is how many equal, independent holdings would spread risk as yours do. Overlap counts how often two holdings both fell.",
    not: "A higher number is not a safer mix in a market-wide fall.", where: ["#/portfolio", "Portfolio: Hidden overlap"] },
];

export const TERMS = [
  ["Range", "The highest price minus the lowest in a period. It measures how far the price travelled, not which way."],
  ["Usual", "The middle value for this stock in this kind of period over earlier stored sessions. Half were above it and half below."],
  ["Regime", "A label for how rough the whole market is, read from India VIX against its own past year."],
  ["Breadth", "How many stocks rose compared with how many fell."],
  ["Delivery", "The share of traded volume that moved into demat accounts instead of being closed the same day."],
  ["Volatility", "How much a price swings, whichever way. A high figure means bigger moves are likely, not that the price will fall."],
  ["Chance of above-usual volatility", "The chance that the next 5 or 20 trading days swing more than this stock normally does, judged against its own past year."],
  ["Volatility (yearly)", "The expected size of swings, scaled to one year so that different periods can be compared."],
  ["9-in-10 price move", "A range meant to contain the price change about 9 times in 10. In testing it held a little less often, and shocks can go far beyond it."],
  ["P/E (price to earnings)", "The share price divided by the last four quarters' earnings per share. No figure is shown when earnings are a loss or quarters are missing."],
  ["Dividend yield", "Dividends per share over the past year divided by the share price. Past dividends do not promise later ones."],
  ["Drawdown", "How far a price fell from an earlier high. It describes the past, not the worst that can happen."],
  ["Beta", "How much a stock has tended to move when the Nifty moved. It is about co-movement, not cause."],
  ["Correlation", "How closely two prices have moved together, from -1 to +1. It can change, often in falls."],
  ["Split and bonus adjustment", "Earlier prices are restated so that a change in the share count does not look like a fall."],
  ["Consolidated and standalone", "Group figures including subsidiaries, against the company's own figures alone."],
  ["Up or down", "Not predicted. Every method tried did no better than a coin flip."],
  ["Accuracy score (AUC)", "If you pick one busy period and one calm period at random, how often the model ranked the busy one higher. 0.5 is guessing."],
  ["Past tests and the forward record", "Past tests reuse history that has been examined many times. The forward record only grades forecasts saved before the outcome, so trust it more."],
  ["Missing or withheld numbers", "Forecasts are hidden when the data is out of date or the kill switch is on."],
];

// A label that opens its definition under itself. Enter or Space opens (a real button), Escape closes and keeps focus on it.
export function term(label, name = label) {
  const text = TERMS.find(([t]) => t === name)?.[1];
  if (!text) return label;
  const box = h("span", { class: "definition", role: "note", hidden: true }, text);
  const show = (on) => { box.hidden = !on; button.setAttribute("aria-expanded", String(on)); };
  const button = h("button", { type: "button", class: "term", "aria-expanded": "false", onclick: () => show(box.hidden) }, label);
  return h("span", { onkeydown: (e) => { if (e.key === "Escape" && !box.hidden) { e.stopPropagation(); show(false); button.focus(); } } }, button, box);
}

const amount = (v) => `₹${Math.round(Math.abs(v)).toLocaleString("en-IN")}`;
const signed = (v) => `${v < 0 ? "−" : "+"}${amount(v)}`;
const NONE = "Not available for your holdings in this copy of the app.";

// The reader's own figures, one list of sentences per question. `data` holds what the app returned; a missing answer is said, never filled in.
export function own(held, { overview, mix, changes, calendar }) {
  const symbols = new Map((overview?.rows || []).map((r) => [r.id, r.symbol]));
  const mine = held.filter(([id]) => symbols.has(id)), ids = new Set(mine.map(([id]) => id));
  const name = (id) => symbols.get(id) || String(id).split(":").pop();
  const out = Object.fromEntries(QUESTIONS.map((q) => [q.key, []]));
  if (!mine.length) {
    for (const q of QUESTIONS) out[q.key] = ["Add your holdings on the Portfolio page to see your own figures here."];
    return out;
  }
  const used = mix?.used?.length ? mix : null;
  if (overview.status === "OK") out.move = overview.rows.filter((r) => ids.has(r.id) && r.h5?.move_low_90 != null).map((r) => `${r.symbol}: ${range(r.h5)} over 5 sessions, 9 times in 10 (to ${overview.data_date}).`);
  else out.move = ["Forecasts are withheld at the moment."];
  if (used) {
    out.move.push(`Your mix: a typical ${used.horizon_days}-day swing of ±${amount(used.typical_move_rupees)} on ${amount(used.amount)} (from ${used.as_of}).`);
    if (used.loss_95) out.loss.push(`A fall larger than ${amount(used.loss_95.rupees)} over ${used.horizon_days} days has been expected about 1 time in 20 (from ${used.as_of}).`);
    for (const r of used.replays || []) out.loss.push(`${r.label[0].toUpperCase()}${r.label.slice(1)}: ${signed(r.rupees)} at today's amounts, on the ${pct(r.covers, 0)} of money that traded then.`);
    if (used.day) out.cause.push(`On ${used.as_of} your mix moved ${signed(used.day.rupees.total)}: market ${signed(used.day.rupees.market)}, sectors ${signed(used.day.rupees.sector)}, the stocks' own ${signed(used.day.rupees.own)}.`);
    out.together.push(`${used.used.length} holding(s) spread risk like ${used.effective_bets.toFixed(1)} independent one(s).`);
    if (used.overlap) out.together.push(`When the market had its worst tenth of days, two of your holdings both fell ${pct(used.overlap.stress, 0)} of the time, against ${pct(used.overlap.calm, 0)} on ordinary days.`);
  }
  const omitted = [...new Set([...held.map(([id]) => id).filter((id) => symbols.size && !ids.has(id)), ...(used?.left_out || [])])];
  if (omitted.length) for (const key of ["move", "loss", "together"]) out[key].push(`Left out for lack of data: ${omitted.map(name).join(", ")}.`);
  if (changes?.covers) {
    const found = (changes.items || []).filter((x) => x.kind === "move" || x.kind === "mix");
    out.unusual = found.length ? found.map((x) => `${x.kind === "mix" ? "Your mix" : name(x.id)} moved ${pct(x.move)} on ${changes.as_of} (${signed(x.rupees)}).`)
      : [`Nothing held passed the thresholds on ${changes.as_of}.`];
    if (changes.covers < 0.999) out.unusual.push(`This covers ${pct(changes.covers, 0)} of your money.`);
  }
  if (calendar?.events) {
    const events = calendar.events.filter((e) => ids.has(e.id));
    out.coming = events.length ? events.map((e) => `${e.date}: ${e.symbol}, ${String(e.kind).replaceAll("_", " ")}.`)
      : [calendar.events.length ? `No event on file for your holdings in the next ${calendar.days} days.` : "No upcoming events are on file."];
  }
  for (const q of QUESTIONS) if (!out[q.key].length) out[q.key] = [NONE];
  return out;
}

export async function guidePage(get) {
  const tools = await import("./desklinks.js").then((m) => m.questionTable()).catch(() => []); // not in the published copy
  setFlag("seenGuide");
  const held = [...holdings];
  const or = (p) => p.catch(() => null);
  const [overview, mix, changes, calendar] = await Promise.all([or(get("/api/overview")), held.length ? quantMix(held) : null,
    held.length ? quantChanges(held) : null, or(get("/api/calendar"))]);
  const yours = own(held, { overview, mix, changes, calendar });
  const preset = h("label", { class: "card" }, h("input", { type: "checkbox", checked: longTerm() || null, onchange: (e) => setLongTerm(e.target.checked) }),
    " Long-term investor view: leave out intraday links and panels. Kept in this browser.");
  return [h("a", { href: "#/today" }, "‹ Today"), ...header("Guide", "Six questions, what each number means, and what it does not"),
    QUESTIONS.map((q) => h("section", { class: "card" }, h("h2", {}, q.question), h("p", {}, q.means), h("p", { class: "dim" }, q.not),
      h("h3", {}, "Yours"), yours[q.key].map((line) => h("p", {}, line)),
      // the calendar needs this computer's server, so the hosted copy has no page to link to
      q.key === "coming" && !calendar ? null : h("p", { class: "links" }, h("a", { href: q.where[0] }, q.where[1])))),
    preset, h("p", { class: "links" }, h("a", { href: "#/summary" }, "My printable summary"), h("a", { href: "#/report" }, "Monthly mix report")),
    ...tools,
    h("h2", {}, "Words used"), h("div", { class: "list" }, TERMS.map(([term, text]) => h("div", { class: "filing" }, h("strong", {}, term), h("p", {}, text)))),
    h("footer", {}, "Research output, not investment advice. Your holdings are saved only in this browser.")];
}
