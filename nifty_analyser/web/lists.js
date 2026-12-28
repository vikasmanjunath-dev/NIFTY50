// Compare, sector, pre-open, meetings and shared-watchlist pages.
import { pct, h, card, stat, chart, legend, meter, range, download, header, csvHead } from "./ui.js";
import { sectorResults } from "./company.js";
import { screenSection } from "./quant.js";
import { watch, notice, get, strength, star } from "./common.js";
import { yearPlace } from "./stock.js";

// The stocks an address asks to compare: up to four known ones, never fewer than two when two exist.
function compared(arg, ids) {
  const chosen = [...new Set((arg || "").split(","))].filter((id) => ids.includes(id)).slice(0, 4);
  for (const id of ids) if (chosen.length < 2 && !chosen.includes(id)) chosen.push(id);
  return chosen;
}

export async function compare(pair) {
  const data = await get("/api/overview");
  const ids = data.rows.map((r) => r.id);
  const chosen = compared(pair, ids);
  const back = h("a", { href: "#/today" }, "‹ Today");
  if (ids.length < 2) return [back, ...header("Compare", "Stocks side by side"), notice(data.status) || card("Not enough forecasts to compare.")];
  const go = (next) => { location.hash = `#/compare/${encodeURIComponent(next.join(","))}`; };
  const options = (current) => [...data.rows].sort((a, b) => a.symbol.localeCompare(b.symbol)).map((r) => h("option", { value: r.id, selected: r.id === current }, r.symbol));
  const picker = (i) => h("select", { "aria-label": `Stock ${i + 1}`, onchange: (e) => { const next = [...chosen]; next[i] = e.target.value; go([...new Set(next)]); } }, options(chosen[i]));
  const more = chosen.length < 4 ? h("select", { "aria-label": "Add a stock", onchange: (e) => go([...chosen, e.target.value]) },
    h("option", { value: "" }, "Add a stock…"), [...data.rows].filter((r) => !chosen.includes(r.id)).sort((a, b) => a.symbol.localeCompare(b.symbol)).map((r) => h("option", { value: r.id }, r.symbol))) : "";
  const fewer = chosen.length > 2 ? h("button", { type: "button", onclick: () => go(chosen.slice(0, -1)) }, "Remove the last") : "";
  const stocks = await Promise.all(chosen.map((id) => get(`/api/stock/${encodeURIComponent(id)}`)));
  const table = await get("/api/quant/screen").catch(() => null);
  // line the two price histories up by date and start both at 100
  const maps = stocks.map((s) => new Map(s.prices));
  const dates = stocks[0].prices.map((p) => p[0]).filter((d) => maps.every((m) => m.has(d)));
  const series = stocks.map((s, i) => ({ name: s.symbol, values: dates.map((d) => (100 * maps[i].get(d)) / maps[i].get(dates[0])) }));
  const rows = ["5", "20"].flatMap((n) => [["chance of above-usual volatility", "prob_above_usual"], ["forecast volatility (yearly)", "forecast_vol_annualised"],
    ["usual volatility (yearly)", "usual_vol_annualised"]].map(([label, key]) => [`${n}-day ${label}`, ...stocks.map((s) => pct(s.forecasts[n]?.[key]))])
    .concat([[`${n}-day 9-in-10 price move`, ...stocks.map((s) => (s.forecasts[n] ? range(s.forecasts[n]) : "–"))],
      [`${n}-day call`, ...stocks.map((s) => (s.forecasts[n] ? strength(s.forecasts[n].prob_above_usual) : "–"))]]));
  const columns = `grid-template-columns:2fr ${"1fr ".repeat(stocks.length)};min-width:${120 + 90 * stocks.length}px`;
  return [back, ...header("Compare", "Stocks side by side"), h("div", { class: "controls" }, chosen.map((_, i) => picker(i)), more, fewer),
    h("div", { class: "list scroller", tabindex: "0", role: "region", "aria-label": "Figures side by side" }, h("div", { class: "row head three", style: columns }, h("span", {}, ""), stocks.map((s) => h("span", {}, s.symbol))),
      rows.map(([label, ...values]) => h("div", { class: "row three", style: columns }, h("span", {}, label), values.map((v) => h("strong", {}, v))))),
    dates.length > 1 ? [h("h2", {}, `Price, past year (${stocks.length === 2 ? "both start" : "each starts"} at 100)`), stocks.length === 2 ? card(legend(stocks[0].symbol, stocks[1].symbol), chart(series, dates, (v) => v.toFixed(0)))
      : series.map((one) => card(h("h3", {}, one.name), chart([one], dates, (v) => v.toFixed(0))))] : [],
    ...[screenSection(table)].flat(Infinity).filter(Boolean),
    h("footer", {}, data.disclaimer)];
}

const sectorRows = (rows) => [["symbol", "chance_above_usual_5d", "forecast_vol", "move_low_90", "move_high_90"],
  ...rows.filter((r) => r.h5).map((r) => [r.symbol, r.h5.prob_above_usual, r.h5.forecast_vol_annualised, r.h5.move_low_90, r.h5.move_high_90])];

export async function sector(name) {
  const d = await get(`/api/sector/${encodeURIComponent(name || "")}`);
  return [h("a", { href: "#/today" }, "‹ Today"), ...header(d.sector, `${d.rows.length} index stocks`), notice(d.status),
    d.correlation != null && h("div", { class: "grid" }, stat("Move together", d.correlation.toFixed(2), "average correlation over the past year; 1 means in lockstep")),
    d.rows.some((r) => r.h5) ? h("p", {}, h("button", { type: "button", onclick: () => download(`${d.sector}-stocks.csv`, sectorRows(d.rows), csvHead("Model forecasts from NSE prices", d.data_date)) }, "Download as CSV")) : "",
    h("h2", {}, "Stocks"), h("div", { class: "list" }, h("div", { class: "row head" }, h("span", {}, "Stock"), h("span", {}, "5-day chance of above-usual volatility"),
      h("span", {}, "Volatility (yearly)"), h("span", {}, "9-in-10 move")),
      d.rows.filter((r) => r.h5).sort((a, b) => b.h5.prob_above_usual - a.h5.prob_above_usual).map((r) => h("a", { class: "row", href: `#/stock/${encodeURIComponent(r.id)}` },
        h("strong", {}, r.symbol), meter(r.h5.prob_above_usual), h("span", {}, pct(r.h5.forecast_vol_annualised)), h("span", { class: "dim" }, range(r.h5))))),
    sectorResults(d.rows), h("footer", {}, d.disclaimer)];
}

const preopenNotes = { HALTED: "Withheld: the kill switch is on.", NOT_RUN: "No list for today yet. Before 09:00, run: python3 scripts/preopen_risk.py",
  NO_SESSION: "No trading session today. The list is made on the morning of each weekday.",
  LOCAL_ONLY: "The pre-open list is only available on the owner's computer." };

export async function preopen() {
  const d = await get("/api/preopen");
  const top = [h("a", { href: "#/today" }, "‹ Today"), ...header("Before the open", d.session ? `For ${d.session}, made ${d.generated.slice(11, 16)}` : "What could make the open eventful")];
  if (d.status !== "OK") return [...top, h("div", { class: "card notice" }, preopenNotes[d.status] || d.status)];
  return [...top, d.after_open ? h("div", { class: "card notice" }, "Made after the market opened: treat as a record, not a preview.") : "",
    h("div", { class: "grid" }, stat("Last US session (S&P 500)", pct(d.us_move), d.us_big ? "a large move (1% or more)" : "an ordinary move"),
      stat("Results due today", d.rows.filter((r) => r.results_today).length, "announced board meetings")),
    h("div", { class: "list" }, h("div", { class: "row head" }, h("span", {}, "Stock"), h("span", {}, "Gap of 1%+ after similar US days"), h("span", {}, "Results"), h("span", {}, "Day's likely spread")),
      d.rows.map((r) => h("a", { class: "row", href: `#/stock/${encodeURIComponent(r.id)}` }, h("strong", {}, r.symbol),
        r.big_gap_share == null ? h("span", { class: "dim" }, "too little history") : meter(r.big_gap_share),
        h("span", {}, r.results_today ? "today" : ""), h("span", { class: "dim" }, r.range_low == null ? "–" : `${pct(r.range_low)} to ${pct(r.range_high)}`)))),
    h("footer", {}, "Past frequencies and announced events. Nothing here says which way a price will open. Not investment advice.")];
}

// Meetings from today onward, grouped by date (a hosted snapshot can be a few days old).
function byDate(items, from) {
  const days = new Map();
  for (const u of [...items].sort((a, b) => a.date.localeCompare(b.date) || a.symbol.localeCompare(b.symbol)))
    if (u.date >= from) days.set(u.date, [...(days.get(u.date) || []), u]);
  return [...days];
}

export async function meetings() {
  const data = await get("/api/overview");
  const days = byDate(data.upcoming, new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" }));
  return [h("a", { href: "#/today" }, "‹ Today"), ...header("Meetings", "Announced board meetings, next 30 days"), notice(data.status),
    ...(days.length ? days.flatMap(([date, list]) => [h("h2", {}, new Date(`${date}T00:00:00`).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", year: date.slice(0, 4) === new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" }).slice(0, 4) ? undefined : "numeric" })),
      h("div", { class: "tiles" }, list.map((u) => h("a", { class: "card", href: `#/stock/${encodeURIComponent(u.id)}` }, h("strong", {}, u.symbol),
        h("div", { class: "dim" }, u.results ? "Results" : "Board meeting"))))]) : [card(data.meetings_on_file === false ? "The meetings file is missing or cannot be read, so meetings are not known. Run the daily refresh." : "No announced meetings.")]),
    h("footer", {}, "Only meetings the companies have already announced.")];
}

// A watchlist sent as a link: only stocks the app knows are shown, and nothing is saved until asked.
const sharedIds = (arg, known) => [...new Set((arg || "").split(","))].map((x) => `NSE:${x}`).filter((id) => known.includes(id)).slice(0, 50);

// The rest of the link: how many names it asks for, and which of the first 50 may be Nifty 500 stocks to look up.
function sharedRest(arg, known) {
  const names = [...new Set((arg || "").split(","))].filter(Boolean);
  return { asked: names.length, first: names.slice(0, 50).join(","), others: names.slice(0, 50).filter((x) => /^[A-Z0-9&-]+$/.test(x) && !known.includes(`NSE:${x}`)) };
}

export async function shared(arg) {
  const data = await get("/api/overview");
  const known = data.rows.map((r) => r.id), rest = sharedRest(arg, known);
  const ids = sharedIds(rest.first, known);
  const rows = data.rows.filter((r) => ids.includes(r.id));
  const wider = await widerStocks(rest.others.map((x) => `NSE:${x}`));
  const hidden = rest.asked - rows.length - wider.length;
  const note = h("p", { class: "dim", role: "status" });
  const add = h("button", { type: "button", class: "primary", onclick: () => {
    [...ids, ...wider.map((x) => x.id)].forEach((id) => watch.add(id));
    try { localStorage.setItem("watch", JSON.stringify([...watch])); note.textContent = "Added to your watchlist."; }
    catch { note.textContent = "This browser would not save the list."; }
  } }, "Add all to my watchlist");
  const tiles = [...rows.map((r) => h("a", { class: "card", href: `#/stock/${encodeURIComponent(r.id)}` }, h("strong", {}, r.symbol),
    h("div", { class: "dim" }, `${pct(r.h5?.prob_above_usual, 0)} chance of a busy week`))),
    ...wider.map(({ d }) => h("a", { class: "card", href: `#/m500/${encodeURIComponent(d.symbol)}` }, h("strong", {}, d.symbol),
      h("div", { class: "dim" }, `${signed(d.latest.ret)} on ${d.date}`)))];
  return [h("a", { href: "#/today" }, "‹ Today"), ...header("Shared list", "A watchlist someone sent you"), notice(data.status),
    ...(tiles.length ? [h("div", { class: "tiles" }, tiles), add, note] : [card("No known stocks in this link.")]),
    hidden ? h("p", { class: "dim" }, `${hidden} name(s) in this link are not shown: unknown here, or past the first 50.`) : "",
    h("footer", {}, data.disclaimer)];
}

// The change in the close over the last n sessions; null without enough history.
export const moveOver = (prices, n) => (prices.length > n ? prices.at(-1)[1] / prices.at(-1 - n)[1] - 1 : null);

export const signed = (v) => (v == null ? "–" : `${v > 0 ? "+" : ""}${pct(v)}`);
// Starred ids outside the Nifty 50, with their Nifty 500 page's figures; one that cannot be fetched is left out.
export async function widerStocks(ids) {
  const found = await Promise.all(ids.map((id) => get(`/api/m500/stock/${encodeURIComponent(id.slice(4))}`).then((d) => (d.latest ? { id, d } : null), () => null)));
  return found.filter(Boolean);
}

export async function myWatch() {
  const back = h("a", { href: "#/summary" }, "‹ My summary"), top = header("My watchlist", "The stocks you starred, side by side. Past moves and dates, no forecast of direction.");
  const ids = [...watch].slice(0, 60);
  if (!ids.length) return [back, ...top, card("Star a stock on ", h("a", { href: "#/today" }, "Today"), " to see it here.")];
  // Ask for a stock page only where there is one: a Nifty 500 star drew a failed request on every visit. With no list, ask for all.
  const known = new Set((await get("/api/overview").catch(() => null))?.rows?.map((r) => r.id));
  const [stocks, calendar] = await Promise.all([Promise.all(ids.map((id) => (known.size && !known.has(id) ? null : get(`/api/stock/${encodeURIComponent(id)}`).catch(() => null)))),
    get("/api/calendar?days=90").catch(() => null)]);
  const columns = ["Stock", "1 session", "5 sessions", "20 sessions", "Place in year", "Results meeting", "Latest filing"];
  const rows = stocks.filter(Boolean).map((d) => {
    const place = yearPlace(d.prices)?.at ?? null;
    const meeting = calendar?.events.find((e) => e.id === d.id && e.kind === "results")?.date || null;
    const last = d.filings?.[0];   // each stock's own newest: a shared newest-100 list left quieter names blank
    const moves = [1, 5, 20].map((n) => moveOver(d.prices, n));
    return { id: d.id, sort: [d.symbol, ...moves, place, meeting, last?.date || null],
      show: [h("a", { href: `#/stock/${encodeURIComponent(d.id)}` }, d.symbol), ...moves.map(signed), pct(place, 0), meeting || (calendar ? "none on file" : "not available"),
        last ? `${last.date.slice(0, 10)}: ${last.category}` : "–"] };
  });
  let by = 0, down = false;
  const body = h("tbody", {});
  const draw = () => {
    body.replaceChildren(...orderRows(rows, by, down).map((r) => h("tr", {}, r.show.map((c, i) => h("td", { "data-label": columns[i] }, c)))));
    heads.forEach((th, i) => th.setAttribute("aria-sort", i === by ? (down ? "descending" : "ascending") : "none"));
  };
  const heads = columns.map((name, i) => h("th", { scope: "col" }, h("button", { type: "button", class: "plain", onclick: () => { down = by === i && !down; by = i; draw(); } }, name)));
  draw();
  // Stocks outside the Nifty 50, starred on their Nifty 500 page: fewer columns, from that page's figures.
  const others = await widerStocks(ids.filter((_, i) => !stocks[i]));
  const wider = others.length ? h("div", { class: "card", tabindex: "0", role: "region", "aria-label": "Starred stocks outside the Nifty 50" }, h("h2", {}, "Outside the Nifty 50"),
    h("table", {}, h("thead", {}, h("tr", {}, ["Stock", "Latest move", "Date", "Watch"].map((c) => h("th", { scope: "col" }, c)))),
      h("tbody", {}, others.map(({ id, d }) => h("tr", {}, [h("a", { href: `#/m500/${encodeURIComponent(d.symbol)}` }, d.symbol), signed(d.latest.ret), d.date, star(id)].map((c) => h("td", {}, c))))))) : "";
  const missing = ids.length - rows.length - others.length;
  return [back, ...top, rows.length ? h("div", { class: "card scroller", tabindex: "0", role: "region", "aria-label": "My watchlist" }, h("table", { class: "stack" }, h("thead", {}, h("tr", {}, heads)), body)) : "", wider,
    h("p", { class: "dim" }, `Moves are changes in the closing price. Place in year: 0% is the lowest close of the past year, 100% the highest.${missing ? ` ${missing} starred stock(s) have no figures here.` : ""}${watch.size > ids.length ? ` Only the first ${ids.length} starred stocks are listed; ${watch.size - ids.length} more are not.` : ""}`)];
}

// Ascending or descending by one column; rows without a value always go last.
function orderRows(rows, by, down) {
  return [...rows].sort((a, b) => {
    const x = a.sort[by], y = b.sort[by];
    if (x === null || y === null) return (x === null) - (y === null);
    return (typeof x === "number" ? x - y : String(x).localeCompare(String(y))) * (down ? -1 : 1);
  });
}
