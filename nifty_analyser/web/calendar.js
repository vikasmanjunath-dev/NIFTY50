// Upcoming company events (T-284). Holdings are matched here, in the browser: nothing about them is sent.
import { card, h, header } from "./ui.js";

const KIND = { results: "Results meeting", meeting: "Board meeting", ex_date: "Ex-date", joins_index: "Joins the index", leaves_index: "Leaves the index" };

// Dated events in the next two weeks for the reader's own names, soonest first (F-217).
export function comingFor(events, names, today, days = 14) {
  const last = new Date(Date.parse(today) + days * 864e5).toISOString().slice(0, 10);
  return events.filter((e) => names.has(e.id) && e.date >= today && e.date <= last).sort((a, b) => a.date.localeCompare(b.date) || a.symbol.localeCompare(b.symbol));
}
// The calendar has Nifty 50 companies only: say how many starred names it could not check (F-903).
export const outsideNote = (starred, covered) => {
  const n = covered?.length ? [...starred].filter((id) => !covered.some((r) => r.id === id)).length : 0;
  return n ? h("p", { class: "dim" }, `The calendar covers Nifty 50 companies only; ${n} of your starred stocks ${n === 1 ? "is" : "are"} outside it: not checked.`) : "";
};
export function comingBlock(events, names, today, outside = "") {
  const soon = comingFor(events, names, today);
  return [h("h2", {}, "Coming for your names, next 14 days"), soon.length ? h("div", { class: "list" }, soon.map((e) => h("a", { class: "filing", href: `#/stock/${encodeURIComponent(e.id)}` },
    h("strong", {}, e.symbol), " ", h("span", { class: "badge" }, KIND[e.kind] || e.kind), h("span", { class: "dim" }, ` ${e.date}${e.detail && e.kind === "ex_date" ? ` · ${e.detail}` : ""}`))))
    : h("p", { class: "dim" }, "No ex-date, meeting or index change on file for your starred or held stocks."), outside];
}

// A Saturday or Sunday date is shown with the Monday that follows: that is the first session it can move.
export function holdingsNote(held, soon, all) {
  if (!held) return "Star a stock or add holdings on the Portfolio page to see theirs first.";
  if (!all) return "Nothing has been announced for your names.";
  return `${all} announced for your names, ${soon || "none"} of them in the next 7 days.`;
}

// Holdings' events dated while the market is shut, or on the first day back: the price cannot react until then.
export function gapSection(gap, mine) {
  if (!gap) return "";
  const inside = mine.filter((e) => e.date >= gap.first && e.date <= gap.reopens);
  return [h("h2", {}, "Events inside the gap"), h("p", { class: "dim" }, `Market closed ${gap.first} to ${gap.last}; reopens ${gap.reopens}. Your names with a date in between or on that day:`),
    inside.length ? h("div", { class: "list" }, inside.map(line)) : card("None announced.")];
}

export function sessionDay(iso) {
  const d = new Date(`${iso}T00:00:00Z`);
  const add = d.getUTCDay() === 6 ? 2 : d.getUTCDay() === 0 ? 1 : 0;
  return new Date(d.getTime() + add * 864e5).toISOString().slice(0, 10);
}
export const byDay = (events) => [...events.reduce((m, e) => m.set(sessionDay(e.date), [...(m.get(sessionDay(e.date)) || []), e]), new Map())].sort();

// iCalendar (RFC 5545): all-day events, text escaped, lines folded at 75 bytes.
const icsEscape = (s) => String(s ?? "").replace(/\\/g, "\\\\").replace(/([;,])/g, "\\$1").replace(/\r?\n/g, "\\n");
const bytes = new TextEncoder();
const fold = (line) => [...line].reduce((out, c) => {
  if (bytes.encode(out.at(-1) + c).length > 74) out.push(" ");
  out[out.length - 1] += c;
  return out;
}, [""]).join("\r\n");
export function icsText(events, asOf) {
  const day = (iso, add = 0) => new Date(Date.parse(`${iso}T00:00:00Z`) + add * 864e5).toISOString().slice(0, 10).replaceAll("-", "");
  const rows = events.flatMap((e) => ["BEGIN:VEVENT", `UID:${day(e.date)}-${e.kind}-${icsEscape(e.id)}-${encodeURIComponent(e.detail || "")}@nifty-analyser`,
    `DTSTAMP:${day(asOf)}T000000Z`, `DTSTART;VALUE=DATE:${day(e.date)}`, `DTEND;VALUE=DATE:${day(e.date, 1)}`,
    `SUMMARY:${icsEscape(`${e.symbol}: ${KIND[e.kind] || e.kind}`)}`,
    `DESCRIPTION:${icsEscape(`${e.detail ? `${e.detail}. ` : ""}As known on ${asOf}. Dates can move: check the exchange filing.`)}`, "END:VEVENT"]);
  return ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//nifty-analyser//calendar//EN", ...rows, "END:VCALENDAR"].map(fold).join("\r\n") + "\r\n";
}

function saveIcs(events, asOf) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([icsText(events, asOf)], { type: "text/calendar" }));
  a.download = `my-company-events-${asOf}.ics`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

const line = (e) => h("div", { class: "filing" }, h("a", { href: `#/stock/${encodeURIComponent(e.id)}` }, h("strong", {}, e.symbol)), " ",
  h("span", { class: "badge" }, KIND[e.kind] || e.kind), h("span", { class: "dim" }, ` ${e.date}${e.detail && e.kind === "ex_date" ? ` · ${e.detail}` : ""}`));

export function calendarNodes(d, held, outside = "") { // held: ids held or watched; both stay in the browser
  const head = header("Calendar", d.as_of ? `The next ${d.days} days, as known on ${d.as_of}` : "Upcoming company events");
  if (d.actions_missing) head.push(h("div", { class: "card notice" }, "The corporate actions file is missing or unreadable: ex-dates are not listed here."));
  if (!d.events?.length) return [...head, card("No upcoming events are on file. Run the daily refresh.")];
  const mine = d.events.filter((e) => held.has(e.id));
  const soon = mine.filter((e) => (Date.parse(e.date) - Date.parse(d.as_of)) / 864e5 <= 7);
  return [...head,
    h("h2", {}, "Your holdings and watchlist"), card(holdingsNote(held.size, soon.length, mine.length)),
    outside,
    mine.length ? h("div", { class: "list" }, mine.map(line)) : "",
    h("p", {}, h("button", { type: "button", disabled: !mine.length, onclick: () => saveIcs(mine, d.as_of) }, "Add these dates to my calendar (.ics)")),
    gapSection(d.gap, mine),
    h("h2", {}, "All companies"), byDay(d.events).map(([day, list]) => [h("h3", {}, day), h("div", { class: "list" }, list.map(line))]),
    h("p", { class: "dim" }, "Meetings are as announced to NSE and can move. Ex-dates are as listed on the day the list was last fetched. On an ex-date the price adjusts for the dividend, split or bonus, so a lower price that day may be only that.")].flat(Infinity);
}
