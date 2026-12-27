// Upcoming company events (T-284). Holdings are matched here, in the browser: nothing about them is sent.
import { card, h, header } from "./ui.js";

const KIND = { results: "Results meeting", meeting: "Board meeting", ex_date: "Ex-date", joins_index: "Joins the index", leaves_index: "Leaves the index" };

// A Saturday or Sunday date is shown with the Monday that follows: that is the first session it can move.
export function holdingsNote(held, soon, all) {
  if (!held) return "Star a stock or add holdings on the Portfolio page to see theirs first.";
  if (!all) return "Nothing has been announced for your names.";
  return `${all} announced for your names, ${soon || "none"} of them in the next 7 days.`;
}

export function sessionDay(iso) {
  const d = new Date(`${iso}T00:00:00Z`);
  const add = d.getUTCDay() === 6 ? 2 : d.getUTCDay() === 0 ? 1 : 0;
  return new Date(d.getTime() + add * 864e5).toISOString().slice(0, 10);
}
export const byDay = (events) => [...events.reduce((m, e) => m.set(sessionDay(e.date), [...(m.get(sessionDay(e.date)) || []), e]), new Map())].sort();

const line = (e) => h("div", { class: "filing" }, h("a", { href: `#/stock/${encodeURIComponent(e.id)}` }, h("strong", {}, e.symbol)), " ",
  h("span", { class: "badge" }, KIND[e.kind] || e.kind), h("span", { class: "dim" }, ` ${e.date}${e.detail && e.kind === "ex_date" ? ` · ${e.detail}` : ""}`));

export function calendarNodes(d, held) { // held: ids held or watched; both stay in the browser
  const head = header("Calendar", d.as_of ? `The next ${d.days} days, as known on ${d.as_of}` : "Upcoming company events");
  if (d.actions_missing) head.push(h("div", { class: "card notice" }, "The corporate actions file is missing or unreadable: ex-dates are not listed here."));
  if (!d.events?.length) return [...head, card("No upcoming events are on file. Run the daily refresh.")];
  const mine = d.events.filter((e) => held.has(e.id));
  const soon = mine.filter((e) => (Date.parse(e.date) - Date.parse(d.as_of)) / 864e5 <= 7);
  return [...head,
    h("h2", {}, "Your holdings and watchlist"), card(holdingsNote(held.size, soon.length, mine.length)),
    mine.length ? h("div", { class: "list" }, mine.map(line)) : "",
    h("h2", {}, "All companies"), byDay(d.events).map(([day, list]) => [h("h3", {}, day), h("div", { class: "list" }, list.map(line))]),
    h("p", { class: "dim" }, "Meetings are as announced to NSE and can move. Ex-dates are as listed on the day the list was last fetched. On an ex-date the price adjusts for the dividend, split or bonus, so a lower price that day may be only that.")].flat(Infinity);
}
