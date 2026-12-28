// One stock's page.
import { pct, h, card, stat, chart, legend, meter, range, download, header, csvHead } from "./ui.js";
import { resultsSection, indexHistorySection, deliverySection } from "./company.js";
import { quantSection, chargesSection } from "./quant.js";
import { shortHistory, sawStock, renamed, star, readGroups, moveToGroup, saveGroups, watchAlso, readNotes, writeNote, notice, get, strength, filingList, companyNames } from "./common.js";
import { meetings } from "./lists.js";
import { filings } from "./filings.js";
import { record } from "./model.js";
import { term } from "./guide.js";
import { promiseLine } from "./explain.js";

function priceCard(prices, notes) {
  const spans = [["1M", 22], ["6M", 126], ["1Y", 260]];
  const holder = h("div");
  const seg = h("div", { class: "segmented", role: "group", "aria-label": "Price range" });
  const show = (n) => {
    const part = prices.slice(-n);
    holder.replaceChildren(chart([{ values: part.map((p) => p[1]) }], part.map((p) => p[0]), (v) => `₹${Math.round(v).toLocaleString("en-IN")}`));
    for (const b of seg.children) b.setAttribute("aria-pressed", Number(b.dataset.n) === n);
  };
  seg.append(...spans.map(([label, n]) => h("button", { type: "button", "data-n": n, onclick: () => show(n) }, label)));
  show(260);
  return card(seg, holder, !notes ? "" : !notes.length ? h("p", { class: "dim" }, "No dividend, bonus or split on file for the last 5 years.") : h("details", {}, h("summary", {}, `Dividends, bonuses and splits, last 5 years (${notes.length})`),
    notes.map((x) => h("div", { class: "dim" }, `${x.date} · ${x.note}`)),
    h("p", { class: "dim" }, "Ex-dates, newest first, from the NSE corporate actions list. On these dates the price can step down because holders receive something, not because the company lost value. The price source may adjust past prices for them.")));
}

// Where the last close sits between the lowest (0) and highest (1) close of the past year; null with under 200 sessions.
export function yearPlace(prices) {
  const closes = prices.slice(-252).map((p) => p[1]);
  if (closes.length < 200) return null;
  const low = Math.min(...closes), high = Math.max(...closes);
  return { low, high, at: high > low ? (closes.at(-1) - low) / (high - low) : 0.5, sessions: closes.length, as_of: prices.at(-1)[0] };
}
const rupees = (v) => `₹${Math.round(v).toLocaleString("en-IN")}`;
function yearCard(prices) {
  const y = yearPlace(prices);
  return y ? stat("Place in the past year's closes", pct(y.at, 0), `0% is the lowest close ${rupees(y.low)}, 100% the highest ${rupees(y.high)}; ${y.sessions} sessions to ${y.as_of}`)
    : stat("Place in the past year's closes", "–", "Not enough history: 200 sessions are needed.");
}

// One row per past test forecast; volatility figures are yearly.
const recordRows = (record) => [["horizon_days", "date", "forecast_vol", "actual_vol"],
  ...Object.entries(record).flatMap(([n, r]) => r.dates.map((d, i) => [Number(n), d, r.forecast[i], r.actual[i]]))];

// Loaded only when a next-day range is present, which is never the case on the hosted copy.
async function sizing(d) {
  if (!d.next_range || !d.prices.length) return null;
  const { sizeCard } = await import("./size.js");
  const [asOf, price] = d.prices.at(-1);
  return [h("h2", {}, "Position size for a chosen risk"), sizeCard(price, d.next_range.high, asOf, d.overnight_gaps)];
}

// Same-sector stocks, highest 5-day chance first.
const sectorPeers = (rows, d) => rows.filter((r) => d.sector && r.sector === d.sector && r.id !== d.id && r.h5).sort((a, b) => b.h5.prob_above_usual - a.h5.prob_above_usual);

function noteCard(id) {
  const said = h("p", { class: "dim", role: "status" }, "Kept only in this browser and in the list you save to a file.");
  const box = h("textarea", { rows: 2, maxlength: 500, style: "width:100%;font:inherit;color:inherit;background:var(--fill);border:0;border-radius:var(--radius);padding:8px 16px",
    oninput: (e) => { if (!writeNote(id, e.target.value)) said.textContent = "This browser did not let the note be saved."; } });
  box.value = readNotes()[id] || "";
  return h("div", { class: "card noprint" }, h("label", {}, "Your private note", box), said);
}

const listed = (days) => `${days.slice(-5).join(", ")}${days.length > 5 ? ` and ${days.length - 5} earlier` : ""}`;
function qualityCard(q) {
  if (!q?.last_bar) return "";
  const gaps = [q.missing.length && `No price for ${q.missing.length} session(s) the index traded: ${listed(q.missing)}.`,
    q.unverified.length && `Large one-day changes not confirmed by any source: ${listed(q.unverified.map((u) => `${u.date} (${pct(u.ret, 0)})`))}.`].filter(Boolean);
  return h("p", { class: "dim" }, `Prices to ${q.last_bar}. `, gaps.length ? gaps.join(" ") : "No known gaps in the prices shown.");
}

function groupCard(id, repaint) {
  const names = Object.keys(readGroups()), mine = Object.entries(readGroups()).find(([, ids]) => ids.includes(id))?.[0] || "";
  const said = h("p", { class: "dim", role: "status" }, "Up to 8 groups. Naming a group also puts this stock on your watchlist.");
  const input = h("input", { list: "group-names", value: mine, maxlength: 30, "aria-label": "Watchlist group", placeholder: "none", onchange: () => {
    const next = moveToGroup(readGroups(), id, input.value), wanted = input.value.trim().slice(0, 30);
    if (wanted && !next[wanted]?.includes(id)) { said.textContent = "Eight groups exist already; use one of them."; return; }
    if (wanted) { watchAlso(id); repaint(); }
    said.textContent = !saveGroups(next) ? "This browser did not let the group be saved." : wanted ? `In group ${wanted}.` : "In no group.";
  } });
  return h("div", { class: "card noprint" }, h("label", {}, "Watchlist group ", input), h("datalist", { id: "group-names" }, names.map((n) => h("option", { value: n }))), said);
}

// One horizon: the chance and its verdict first, then the supporting figures as labelled rows.
function forecastCard(d, n, v) {
  const rows = [[term("Forecast volatility (yearly)", "Volatility (yearly)"), pct(v.forecast_vol_annualised)], ["This stock's usual", pct(v.usual_vol_annualised)],
    [term("9-in-10 price move"), range(v)], d.peers[n] && [`Other ${d.sector} stocks, average chance`, pct(d.peers[n].sector_average, 0)],
    d.range_held?.[n] && ["Range held last year, all stocks", pct(d.range_held[n], 0)]].filter(Boolean);
  return h("div", { class: "card stat" }, h("small", {}, `Next ${n} days`), h("b", {}, pct(v.prob_above_usual, 0)),
    h("small", {}, term("chance of above-usual volatility", "Chance of above-usual volatility")), h("span", { class: "badge verdict" }, strength(v.prob_above_usual)),
    h("dl", { class: "facts" }, rows.map(([name, value]) => [h("dt", {}, name), h("dd", {}, value)])),
    h("small", { class: "dim", style: "display:block" }, `Range: ${promiseLine(d.promises, `${n}-day 90% range`)}`), h("small", { class: "dim", style: "display:block" }, `Chance: ${promiseLine(d.promises, `${n}-day probability level`)}`));
}

// One printable page: range, forecasts with their record, what is coming. `calendar` is null where the app has none.
export function sheetParts(d, calendar) {
  const table = (head, rows) => h("div", { class: "card" }, h("table", {}, h("thead", {}, h("tr", {}, head.map((c) => h("th", { scope: "col" }, c)))),
    h("tbody", {}, rows.map((r) => h("tr", {}, r.map((c) => h("td", /^\d{4}-\d\d-\d\d$/.test(c) ? { class: "date" } : {}, c)))))));
  const f = Object.entries(d.forecasts).sort(([a], [b]) => a - b);
  const graded = d.forward.filter((x) => x.inside_range != null), inside = graded.filter((x) => x.inside_range).length;
  const coming = calendar ? calendar.events.filter((e) => e.id === d.id) : null;
  const last = d.prices.at(-1);
  return [header("Stock sheet", `${d.symbol}${d.sector ? ` · ${d.sector}` : ""}${last ? ` · close ₹${last[1].toLocaleString("en-IN")} on ${last[0]}` : ""}`),
    notice(d.status),
    h("h2", {}, "How far it may move (size, not direction)"),
    f.length ? table(["Horizon", "Chance of above-usual volatility", "9-in-10 price move", "Volatility (yearly)", "Data to"],
      f.map(([n, v]) => [`${n} days`, pct(v.prob_above_usual, 0), range(v), pct(v.forecast_vol_annualised), v.data_date])) : h("p", {}, "No forecast is shown for this stock at the moment."),
    d.next_range ? h("p", {}, `Next trading day, high to low, 8 days in 10: ${pct(d.next_range.low)} to ${pct(d.next_range.high)} (from ${d.next_range.data_date}).`) : null,
    h("p", { class: "dim" }, graded.length ? `Saved forecasts of this stock that have matured: the price stayed inside its range ${inside} of ${graded.length} times.` : "No saved forecast of this stock has matured yet."),
    f.some(([n]) => d.range_held?.[n]) ? h("p", { class: "dim" }, `Past tests, all stocks: range held ${f.filter(([n]) => d.range_held?.[n]).map(([n]) => `${pct(d.range_held[n], 0)} (${n} days)`).join(", ")}.`) : null,
    h("h2", {}, "Announced ahead"),
    coming == null ? h("p", {}, "The calendar is not available in this copy.") : coming.length
      ? table(["Date", "What"], coming.map((e) => [e.date, e.kind === "ex_date" ? `Ex-date: ${e.detail}` : String(e.kind).replaceAll("_", " ")]))
      : h("p", {}, `Nothing on file for the next ${calendar.days} days.`),
    h("h2", {}, "Latest filings"), d.filings.length ? table(["Date", "Type"], d.filings.slice(0, 6).map((x) => [x.date, x.category])) : h("p", {}, "None on file."),
    h("p", { class: "dim" }, d.disclaimer)].flat(Infinity).filter(Boolean);
}

export async function sheet(id) {
  const [d, calendar] = await Promise.all([get(`/api/stock/${encodeURIComponent(id)}`), get("/api/calendar?days=90").catch(() => null)]);
  return [h("a", { href: `#/stock/${encodeURIComponent(d.id)}`, class: "noprint" }, `‹ ${d.symbol}`),
    h("p", { class: "noprint" }, h("button", { type: "button", class: "primary noprint", onclick: () => print() }, "Print or save as PDF")), h("div", { class: "report" }, sheetParts(d, calendar))];
}

// The page's filings, narrowed by a button per category present. One category needs no buttons.
function byCategory(filings) {
  const names = [...new Set(filings.map((x) => x.category))].sort();
  if (names.length < 2) return filingList(filings);
  const holder = h("div", {}, filingList(filings));
  const chips = h("div", { class: "jumps noprint", role: "group", "aria-label": "Filter filings by category" }, ["All", ...names].map((name, i) =>
    h("button", { type: "button", "aria-pressed": !i, onclick: (e) => {
      for (const b of chips.children) b.setAttribute("aria-pressed", b === e.currentTarget);
      holder.replaceChildren(filingList(i ? filings.filter((x) => x.category === name) : filings));
    } }, name)));
  return [chips, holder];
}

// Shown only where those pages exist: the published copy has no limits or journal.
export function ownLinks(id) {
  const row = h("p", { class: "links" });
  get("/api/limits").then(() => row.replaceChildren(h("a", { href: `#/limits/${encodeURIComponent(id)}` }, "Set a limit"),
    h("a", { href: `#/journal/${encodeURIComponent(id)}` }, "Write a decision"))).catch(() => {});
  return row;
}

export async function stock(name) {
  // A typed address may carry the bare symbol (#/stock/TCS); the server takes exact ids only.
  const id = name && `NSE:${name.toUpperCase().replace(/^NSE:/, "")}`;
  const [d, renames] = await Promise.all([get(`/api/stock/${encodeURIComponent(id)}`).catch((e) => ({ error: e })), get("/api/renames").catch(() => ({}))]);
  if (d.error) {
    const [rows, wider] = await Promise.all([get("/api/overview").then((o) => o.rows, () => []), get("/api/m500/symbols").catch(() => [])]);
    const found = renamed(id.slice(4), renames, rows, wider);
    if (!found) throw d.error;
    return [...header(found.symbol, found.line ? `${found.symbol} was ${found.line}.` : "Listed under this symbol."), card(h("a", { href: found.to }, `Open ${found.symbol}`))];
  }
  const was = renamed(d.id.split(":")[1], renames, [d], []);
  sawStock(d.id);
  const company = (await companyNames())[d.symbol];
  const size = await sizing(d).catch(() => null);
  const [quant, measures] = await Promise.all([`/api/quant/stock/${encodeURIComponent(id)}`, "/api/quant/measures"].map((url) => get(url).catch(() => null)));
  const others = sectorPeers((await get("/api/overview").catch(() => ({ rows: [] }))).rows, d);
  const f = Object.entries(d.forecasts).sort(([a], [b]) => a - b);
  const title = h("div", { class: "title" }, h("h1", {}, d.symbol), star(d.id));
  if (was?.line && was.symbol === d.symbol) title.append(h("small", { class: "dim" }, was.line));
  const repaint = () => title.querySelector("button").replaceWith(star(d.id));
  const parts = [h("a", { href: "#/today" }, "‹ Today"), title, ownLinks(d.id), company ? h("p", { class: "dim" }, company) : "", h("p", { class: "sub" }, d.sector ? h("a", { href: `#/sector/${encodeURIComponent(d.sector)}` }, d.sector) : "", " · ", h("a", { href: `#/compare/${encodeURIComponent(d.id)}` }, "Compare with another"), " · ", h("a", { href: `#/sheet/${encodeURIComponent(d.id)}` }, "One-page sheet")), notice(d.status), noteCard(d.id), groupCard(d.id, repaint),
    h("div", { class: "grid forecasts" }, f.map(([n, v]) => forecastCard(d, n, v))),
    d.next_range && [h("h2", {}, "Next trading day: how wide?"), h("div", { class: "grid" },
      stat("High-to-low spread, 8 days in 10", `${pct(d.next_range.low)} to ${pct(d.next_range.high)}`, `usual 14-day average: ${pct(d.next_range.atr)}`),
      stat("Live check so far", d.next_range.score.n ? pct(d.next_range.score.coverage_80, 0) : "–",
        d.next_range.score.n ? `inside the band over ${d.next_range.score.sessions} saved day(s); target 80%` : "no saved band has matured yet")),
      h("p", { class: "dim" }, `Fixed at the close of ${d.next_range.data_date}. It does not say which way the price will move, and an opening gap can jump past it. Not a stop-loss level.`)],
    size,
    quantSection(quant, measures?.measures || []),
    quant ? chargesSection() : "",
    d.time_of_day && [h("h2", {}, "When in the day does it usually move?"), h("div", { class: "list" }, d.time_of_day.buckets.map(([time, share]) =>
      h("div", { class: "filing bar" }, h("strong", {}, time), meter(Math.min(1, share / Math.max(...d.time_of_day.buckets.map((b) => b[1])))), h("span", { class: "dim" }, pct(share))))),
      h("p", { class: "dim" }, `Average over ${d.time_of_day.days} past sessions, figures are each half hour's share of the day's movement, starting at the time shown (the last is 15 minutes). Describes the past; not live, no direction.`)],
    d.short_history && h("div", { class: "card notice" }, shortHistory(d.short_history)),
    h("h2", {}, "Price"), yearCard(d.prices), priceCard(d.prices, d.actions_missing ? null : d.price_notes), qualityCard(d.quality),
    d.limit_days && h("p", { class: "dim" }, `Closed at a price limit on ${d.limit_days.days} of ${d.limit_days.sessions} sessions, ${d.limit_days.from} to ${d.limit_days.to} (read from the day's price bar, not an exchange list).`),
    d.actions_missing && h("div", { class: "card notice" }, "The corporate actions file is missing or unreadable: dividends, splits and bonuses are not marked here."),
    h("p", {}, h("button", { type: "button", onclick: () => download(`${d.symbol}-prices.csv`, [["date", "close"], ...d.prices], csvHead("Daily closing prices as stored (price source may adjust past prices)", d.prices.at(-1)?.[0])) }, "Prices as CSV"), " ",
      Object.keys(d.record).length ? h("button", { type: "button", onclick: () => download(`${d.symbol}-test-forecasts.csv`, recordRows(d.record), csvHead("Past test forecasts, not the live record", d.prices.at(-1)?.[0])) }, "Test forecasts as CSV") : ""),
    resultsSection(d.symbol, d.results, d.results_old, d.results_summary), deliverySection(d.delivery), indexHistorySection(d.index_history),
    Object.entries(d.record).map(([n, r]) => [h("h2", {}, `${n}-day volatility: forecast against what happened`),
      card(legend("Forecast", "Actual"), chart([{ name: "forecast", values: r.forecast }, { name: "actual", values: r.actual }], r.dates, (v) => pct(v, 0)),
        h("p", { class: "dim" }, "Past test forecasts, each made without seeing its outcome. Not the live record."))]),
    h("h2", {}, "Saved forecasts (live record)"), h("div", { class: "list" }, d.forward.length ? d.forward.map((x) => h("div", { class: "filing" },
      h("strong", {}, x.date), ` · ${x.horizon}-day · said ${pct(x.prob, 0)} · `, x.above_usual == null
        ? h("span", { class: "badge" }, x.days_left == null ? "cannot be graded: that day's price is missing" : `pending, ${x.days_left} trading days left`)
        : h("span", { class: `badge ${x.above_usual === x.prob > 0.5 ? "OK" : "STALE"}` }, x.above_usual ? "was above usual" : "stayed usual or calmer"),
      x.inside_range != null && ` · price ${x.inside_range ? "stayed inside" : "went outside"} its range`))
      : h("div", { class: "empty" }, d.forward_hidden ? "" : "None saved yet.")),
    d.forward_hidden ? h("p", { class: "dim" }, `${d.forward_hidden} still waiting for their outcome are withheld while the kill switch is on.`) : "",
    d.unusual && [h("h2", {}, "How unusual is now?"), card(h("p", {}, `Volatility over the last 20 days was ${pct(d.unusual.now)} a year, as high as or higher than ${pct(d.unusual.rank, 0)} of the last ${d.unusual.windows} twenty-day windows.`),
      chart([{ values: d.unusual.history.map((x) => x[1]) }], d.unusual.history.map((x) => x[0]), (v) => pct(v, 0)))],
    d.results_moves && [h("h2", {}, "Around past results"), h("div", { class: "grid" },
      stat("Typical 2-day move at results", `±${pct(d.results_moves.typical_results)}`, `last ${d.results_moves.events.length} results meetings`),
      stat("Typical 2-day move otherwise", `±${pct(d.results_moves.typical_any)}`, "past year")),
      h("div", { class: "list" }, d.results_moves.events.map((x) => h("div", { class: "filing" }, h("strong", {}, x.date), ` · ${x.move > 0 ? "+" : ""}${pct(x.move)}`)))],
    h("h2", {}, "Announced board meetings"), h("div", { class: "list" }, d.meetings.length ? d.meetings.map((m) =>
      h("div", { class: "filing" }, h("strong", {}, m.date), " ", m.results && h("span", { class: "badge" }, "Results"))) : h("div", { class: "empty" }, "None on record.")),
    others.length ? [h("h2", {}, `Other ${d.sector} stocks`), h("div", { class: "tiles" }, others.map((r) => h("a", { class: "card", href: `#/stock/${encodeURIComponent(r.id)}` },
      h("strong", {}, r.symbol), h("div", { class: "dim" }, `${pct(r.h5.prob_above_usual, 0)} chance of a busy week`))))] : "",
    h("h2", {}, "Latest filings"), byCategory(d.filings), h("footer", {}, d.disclaimer)];
  const tools = await import("./desklinks.js").then((m) => m.stockTools(d.symbol)).catch(() => []); // not in the published copy
  parts.splice(-1, 0, tools);
  return withJumps(parts.flat(Infinity).filter(Boolean));
}

const SHORT_NAMES = [[/^Tools for/, "Tools"], [/^Next trading day/, "Next day"], [/^Position size/, "Position size"], [/^When in the day/, "Time of day"],
  [/^Numbers on this stock/, "Numbers"], [/^What trading this costs/, "Costs"], [/^(\d+)-day volatility/, "$1-day history"], [/^Saved forecasts/, "Live record"], [/^How unusual/, "How unusual"], [/^Around past results/, "Results"],
  [/^Latest quarterly results/, "Earnings"], [/^Delivery/, "Delivery"], [/^Announced board meetings/, "Meetings"], [/^Other /, "Sector"], [/^Latest filings/, "Filings"]];
const shortName = (title) => { const hit = SHORT_NAMES.find(([pattern]) => pattern.test(title)); return hit ? title.match(hit[0])[0].replace(hit[0], hit[1]) : title; };

// The stock page is long: one button per section, placed under the title block. (Plain anchors would change the route.)
function withJumps(nodes) {
  const headings = nodes.filter((n) => n.tagName === "H2");
  const bar = h("div", { class: "jumps noprint", role: "group", "aria-label": "Jump to a section" }, headings.map((head) => {
    head.tabIndex = -1;
    return h("button", { type: "button", onclick: () => { head.scrollIntoView(); head.focus({ preventScroll: true }); } }, shortName(head.textContent));
  }));
  const at = nodes.findIndex((n) => n.classList?.contains("sub")) + 1;
  return [...nodes.slice(0, at), bar, ...nodes.slice(at)];
}
