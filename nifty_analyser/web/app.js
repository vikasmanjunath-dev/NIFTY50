// All text from the server is added with textContent (never innerHTML): filing text is untrusted.
import { pct, h, card, stat, header, chart, legend, meter, range, download, BUSY } from "./ui.js";
import { markets, m500 } from "./market500.js";
import { resultsSection, deliverySection, flowsSection, reportedSection, sectorResults, shortcutHelp } from "./company.js";
import { reviewNodes } from "./review.js";
import { calendarNodes } from "./calendar.js";
import { quantSection, quantMix, mixSection, promiseSection, screenSection, chargesSection, whatIfSection } from "./quant.js";

const view = document.getElementById("view");
// Ids keep a renamed company's old ticker, so people can still search by it.
const oldName = (id) => id.split(":").pop();
const state = { horizon: "5", query: "", sort: "prob", only: "all" };

// The watchlist is a per-browser convenience; storage can be unavailable (private windows).
// Damaged browser storage must not leave the whole app blank.
const storedList = (key) => { try { const v = JSON.parse(localStorage.getItem(key)); return Array.isArray(v) ? v : []; } catch { return []; } };
const watch = new Set(storedList("watch"));
let alertAt = (() => { try { return Number(localStorage.getItem("alertAt")) || 0.7; } catch { return 0.7; } })();

// A restored file is untrusted input: keep only well-formed ids and positive amounts.
function readSaved(text) {
  const data = JSON.parse(text), ok = (id) => typeof id === "string" && /^NSE:[A-Z0-9&-]+$/.test(id);
  return {
    watch: (Array.isArray(data.watch) ? data.watch : []).filter(ok),
    holdings: (Array.isArray(data.holdings) ? data.holdings : []).filter((x) => Array.isArray(x) && ok(x[0]) && Number.isFinite(x[1]) && x[1] > 0 && x[1] < 1e12).map((x) => [x[0], x[1]]),
  };
}

function toggleWatch(id) {
  watch.has(id) ? watch.delete(id) : watch.add(id);
  try { localStorage.setItem("watch", JSON.stringify([...watch])); } catch { /* keep it for this visit only */ }
}
function star(id, after) {
  const b = h("button", { class: "star", type: "button" });
  const paint = () => { b.textContent = watch.has(id) ? "★" : "☆"; b.setAttribute("aria-pressed", watch.has(id));
    b.setAttribute("aria-label", watch.has(id) ? "Remove from watchlist" : "Add to watchlist"); };
  b.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); toggleWatch(id); paint(); after?.(); });
  paint();
  return b;
}
// Light, dark, or whatever the device says.
const THEMES = [["auto", "Match this device"], ["light", "Light"], ["dark", "Dark"]];
const savedTheme = () => { try { return localStorage.getItem("theme"); } catch { return null; } };
function applyTheme(choice) {
  if (choice === "light" || choice === "dark") document.documentElement.dataset.theme = choice;
  else delete document.documentElement.dataset.theme;
}
applyTheme(savedTheme());
const appearance = () => h("select", { "aria-label": "Appearance", onchange: (e) => { applyTheme(e.target.value);
  try { localStorage.setItem("theme", e.target.value); } catch { /* this visit only */ } } },
  THEMES.map(([v, t]) => h("option", { value: v, selected: (savedTheme() || "auto") === v }, `Appearance: ${t}`)));

// Board choices persist; anything unexpected in storage is ignored.
try {
  const saved = JSON.parse(localStorage.getItem("view")) || {};
  if (["5", "20"].includes(saved.horizon)) state.horizon = saved.horizon;
  if (["prob", "calm", "jump", "vol", "name"].includes(saved.sort)) state.sort = saved.sort;
  if (["all", "watch"].includes(saved.only)) state.only = saved.only;
} catch { /* defaults */ }
const remember = () => { try { localStorage.setItem("view", JSON.stringify({ horizon: state.horizon, sort: state.sort, only: state.only })); } catch { /* this visit only */ } };

const notices = { HALTED: "Forecasts are withheld: the kill switch is on.", STALE: "Forecasts are withheld: the data is out of date. Run scripts/daily_refresh.py.",
  NO_DATA: "No forecasts yet. Run scripts/forecast_volatility.py." };
const notice = (status) => notices[status] && h("div", { class: "card notice" }, notices[status]);

async function get(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(res.status === 404 ? "Not found." : `The server returned ${res.status}.`);
  return res.json();
}

const mood = (m) => m ? [h("h2", {}, "Market mood"), h("details", { class: "card" },
  h("summary", {}, `India VIX ${m.vix} on ${m.date}: higher than ${pct(m.rank, 0)} of days in the past year`),
  chart([{ values: m.history.map((x) => x[1]) }], m.history.map((x) => x[0]), (v) => v.toFixed(1)),
  h("p", { class: "dim" }, "VIX reflects how much the options market expects the Nifty to swing. It says nothing about direction."))] : [];

// "jump" ranks by forecast volatility relative to the stock's own usual level.
const sorters = (key) => ({ prob: (a, b) => b[key].prob_above_usual - a[key].prob_above_usual,
  calm: (a, b) => a[key].prob_above_usual - b[key].prob_above_usual,
  jump: (a, b) => b[key].forecast_vol_annualised / b[key].usual_vol_annualised - a[key].forecast_vol_annualised / a[key].usual_vol_annualised,
  vol: (a, b) => b[key].forecast_vol_annualised - a[key].forecast_vol_annualised, name: (a, b) => a.symbol.localeCompare(b.symbol) });

async function today() {
  const data = await get("/api/overview");
  const list = h("div", { class: "list" });
  const count = h("p", { class: "dim", "aria-live": "polite" });
  const draw = () => {
    remember();
    const key = `h${state.horizon}`;
    const q = state.query.trim().toLowerCase();
    const rows = data.rows.filter((r) => r[key] && `${r.symbol} ${oldName(r.id)} ${r.sector || ""}`.toLowerCase().includes(q) && (state.only === "all" || watch.has(r.id)));
    rows.sort(sorters(key)[state.sort] || sorters(key).prob);
    list.replaceChildren(h("div", { class: "row head" }, h("span", {}, "Stock"), h("span", {}, "Chance of above-usual volatility"),
      h("span", {}, "Volatility (yearly)"), h("span", {}, "9-in-10 price move")),
      ...rows.map((r) => h("a", { class: "row", href: `#/stock/${encodeURIComponent(r.id)}` },
        h("span", { class: "name" }, star(r.id, draw), h("span", {}, h("strong", {}, r.symbol), h("div", { class: "dim" }, r.sector || ""))), h("span", {}, meter(r[key].prob_above_usual), h("small", { class: "strength" }, strength(r[key].prob_above_usual))),
        h("span", {}, pct(r[key].forecast_vol_annualised)), h("span", { class: "dim" }, range(r[key])))),
      ...(rows.length ? [] : [h("div", { class: "empty" }, state.only === "watch" ? "Tap ☆ beside a stock to add it to your watchlist." : "No matching stocks.")]));
    const strong = data.rows.filter((r) => r[key] && (r[key].prob_above_usual >= 0.7 || r[key].prob_above_usual <= 0.3)).length;
    count.textContent = `${rows.length} stocks · next ${state.horizon} trading days · ${strong ? `${strong} strong call${strong === 1 ? "" : "s"} (70% or more either way)` : "no strong calls: every chance is between 30% and 70%, so treat them as weak"}`;
    for (const b of seg.children) b.setAttribute("aria-pressed", b.dataset.h === state.horizon);
    const c = data.changes[state.horizon];
    moved.replaceChildren(...(c && c.rows.length ? [h("h2", {}, `Biggest changes since ${c.since}`), h("div", { class: "tiles" }, c.rows.map((m) =>
      h("a", { class: "card", href: `#/stock/${encodeURIComponent(m.id)}` }, h("strong", {}, m.symbol),
        h("div", { class: "dim" }, `${m.now > m.before ? "▲" : "▼"} ${pct(m.before, 0)} → ${pct(m.now, 0)}`))))] : []));
    for (const b of which.children) b.setAttribute("aria-pressed", b.dataset.w === state.only);
    const groups = new Map();
    for (const r of data.rows) if (r[key]) groups.set(r.sector, [...(groups.get(r.sector) || []), r[key].prob_above_usual]);
    sectors.replaceChildren(...[...groups].map(([name, v]) => [name, v.reduce((a, b) => a + b, 0) / v.length, v.length]).sort((a, b) => b[1] - a[1])
      .map(([name, mean, n]) => h("button", { class: "tile", type: "button", style: `--heat:${Math.max(0, Math.min(1, (mean - 0.35) / 0.35))}`,
        onclick: () => { state.query = state.query === name ? "" : name; search.value = state.query; draw(); board.focus({ preventScroll: true }); board.scrollIntoView(); } },
        h("strong", {}, name || "Other"), h("span", {}, `${pct(mean, 0)} · ${n}`))));
  };
  const sectors = h("div", { class: "tiles" }), moved = h("div"), board = h("h2", { tabindex: "-1" }, "All stocks");
  const which = h("div", { class: "segmented", role: "group", "aria-label": "Show" }, [["all", "All"], ["watch", "Watchlist"]].map(([v, t]) =>
    h("button", { "data-w": v, type: "button", onclick: () => { state.only = v; draw(); } }, t)));
  const seg = h("div", { class: "segmented", role: "group", "aria-label": "Horizon" }, ["5", "20"].map((n) =>
    h("button", { "data-h": n, onclick: () => { state.horizon = n; draw(); } }, `${n} days`)));
  const sort = h("select", { "aria-label": "Sort by", onchange: (e) => { state.sort = e.target.value; draw(); } },
    [["prob", "Highest chance"], ["calm", "Lowest chance"], ["jump", "Furthest above own usual"], ["vol", "Most volatile"], ["name", "Name"]].map(([v, t]) => h("option", { value: v, selected: state.sort === v }, t)));
  const search = h("input", { type: "search", placeholder: "Search stock or sector", value: state.query, "aria-label": "Search",
    oninput: (e) => { state.query = e.target.value; draw(); } });
  const scored = data.rows.filter((r) => r.h5), high = scored.filter((r) => r.h5.prob_above_usual >= BUSY).length;
  const parts = [...header("Today", data.data_date ? `Market data to ${data.data_date}` : "Waiting for data"),
    h("p", { class: "links" }, h("a", { href: "#/preopen" }, "Before the open"), h("a", { href: "#/meetings" }, "Meetings calendar"), h("a", { href: "#/markets" }, "Nifty 500"), h("a", { href: "#/summary" }, "My printable summary"), h("a", { href: "#/review" }, "Past week"), h("a", { href: "#/calendar" }, "Calendar"), h("a", { href: "#/guide" }, "What do these numbers mean?")), notice(data.status)];
  // Watched stocks worth a look: a high chance of a busy spell, or a meeting already announced.
  const watchlist = () => {
    const hits = data.rows.filter((r) => watch.has(r.id)).map((r) => ({ r, chance: r.h5?.prob_above_usual, meeting: data.upcoming.find((u) => u.id === r.id) }))
      .filter((x) => x.chance >= alertAt || x.meeting);
    return hits.length ? [h("h2", {}, "On your watchlist"), h("div", { class: "tiles" }, hits.map(({ r, chance, meeting }) =>
      h("a", { class: "card", href: `#/stock/${encodeURIComponent(r.id)}` }, h("strong", {}, r.symbol),
        h("div", { class: "dim" }, [chance >= alertAt ? `${pct(chance, 0)} chance of a busy week` : "", meeting ? `meeting ${meeting.date}` : ""].filter(Boolean).join(" · ")))))] : [];
  };
  const news = h("div");
  if (watch.size) { // loaded after the page so it never delays the board
    get(`/api/filings?limit=6&instrument=${encodeURIComponent([...watch].join(","))}`).then((items) => {
      if (items.length) news.replaceChildren(h("h2", {}, "Latest filings from your watchlist"), filingList(items));
    }).catch(() => { /* the board works without it */ });
  }
  if (data.age_days >= 3) { // weekends make 1-2 days normal
    parts.push(h("div", { class: "card notice" }, `These figures use data from ${data.age_days} days ago. `, h("a", { href: "#/system" }, "Refresh on the System page")));
  }
  if (data.rows.length) {
    parts.push(h("div", { class: "card hero" }, h("b", {}, scored.length ? `${high} of ${scored.length}` : "No forecasts yet"),
      h("p", {}, scored.length ? `stocks have a ${pct(BUSY, 0)} or higher chance of a busier week than usual.` : "Forecasts appear here once the daily refresh has run."),
      h("p", { class: "dim" }, "Size of moves only. Up or down is not predictable here.")),
      watchlist(), news, board, h("div", { class: "controls" }, seg, which, search, sort, h("button", { type: "button", onclick: () => download(`volatility-${data.data_date}.csv`,
        [["symbol", "sector", "horizon_days", "prob_above_usual", "forecast_vol", "usual_vol", "move_low_90", "move_high_90", "data_date"],
          ...data.rows.flatMap((r) => ["5", "20"].filter((n) => r[`h${n}`]).map((n) => { const f = r[`h${n}`]; return [r.symbol, r.sector, Number(n),
            f.prob_above_usual, f.forecast_vol_annualised, f.usual_vol_annualised, f.move_low_90, f.move_high_90, data.data_date]; }))]) }, "Export CSV")), count, list, moved, h("h2", {}, "By sector"), sectors,
      data.upcoming.length ? [h("h2", {}, "Announced meetings, next 30 days"), h("div", { class: "tiles" }, data.upcoming.map((u) =>
        h("a", { class: "card", href: `#/stock/${encodeURIComponent(u.id)}` }, h("strong", {}, u.symbol),
          h("div", { class: "dim" }, `${u.date}${u.results ? " · Results" : ""}`))))] : [],
      reportedSection(data.reported), flowsSection(data.flows), mood(data.market));
    draw();
  }
  parts.push(h("footer", {}, data.disclaimer));
  return parts;
}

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
  return card(seg, holder, notes?.length ? h("details", {}, h("summary", {}, `Dividends, bonuses and splits in this period (${notes.length})`),
    notes.map((x) => h("div", { class: "dim" }, `${x.date} · ${x.note}`)),
    h("p", { class: "dim" }, "On these dates the price can step down because holders receive something, not because the company lost value.")) : "");
}

// Cmd-K / Ctrl-K: jump to a stock from anywhere.
async function switcher() {
  if (document.querySelector("dialog[open]")) return;
  const rows = (await get("/api/overview")).rows.slice().sort((a, b) => a.symbol.localeCompare(b.symbol));
  const input = h("input", { type: "search", placeholder: "Stock symbol", "aria-label": "Stock symbol", autocomplete: "off" });
  const list = h("div", { class: "list" });
  const typed = () => input.value.trim().toLowerCase();
  const matches = () => rows.filter((r) => [r.symbol, oldName(r.id)].some((name) => name.toLowerCase().startsWith(typed()))).slice(0, 8);
  const draw = () => list.replaceChildren(...matches().map((r) => h("a", { class: "filing", href: `#/stock/${encodeURIComponent(r.id)}`, onclick: () => box.close() }, r.symbol)));
  const box = h("dialog", { "aria-label": "Go to stock" }, h("form", { onsubmit: (e) => { e.preventDefault(); const first = matches()[0];
    if (first) location.hash = `#/stock/${encodeURIComponent(first.id)}`; box.close(); } }, input), list);
  input.addEventListener("input", draw);
  box.addEventListener("close", () => box.remove());
  document.body.append(box);
  draw();
  box.showModal();
  input.focus();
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

// Plain words for how far a chance is from even: most are close to it, and that should be visible.
const strength = (p) => (p >= 0.7 ? "Strong call: busier than usual" : p <= 0.3 ? "Strong call: calmer than usual"
  : p >= 0.6 ? "Leaning busier" : p <= 0.4 ? "Leaning calmer" : "Close to even: weak call");

// One horizon: the chance and its verdict first, then the supporting figures as labelled rows.
function forecastCard(d, n, v) {
  const rows = [["Forecast volatility (yearly)", pct(v.forecast_vol_annualised)], ["This stock's usual", pct(v.usual_vol_annualised)],
    ["9-in-10 price move", range(v)], d.peers[n] && [`Other ${d.sector} stocks, average chance`, pct(d.peers[n].sector_average, 0)],
    d.range_held?.[n] && ["Range held last year, all stocks", pct(d.range_held[n], 0)]].filter(Boolean);
  return h("div", { class: "card stat" }, h("small", {}, `Next ${n} days`), h("b", {}, pct(v.prob_above_usual, 0)),
    h("small", {}, "chance of above-usual volatility"), h("span", { class: "badge verdict" }, strength(v.prob_above_usual)),
    h("dl", { class: "facts" }, rows.map(([name, value]) => [h("dt", {}, name), h("dd", {}, value)])));
}

async function stock(id) {
  const d = await get(`/api/stock/${encodeURIComponent(id)}`);
  const size = await sizing(d).catch(() => null);
  const [quant, measures] = await Promise.all([`/api/quant/stock/${encodeURIComponent(id)}`, "/api/quant/measures"].map((url) => get(url).catch(() => null)));
  const others = sectorPeers((await get("/api/overview").catch(() => ({ rows: [] }))).rows, d);
  const f = Object.entries(d.forecasts).sort(([a], [b]) => a - b);
  const parts = [h("a", { href: "#/today" }, "‹ Today"), h("div", { class: "title" }, h("h1", {}, d.symbol), star(d.id)), h("p", { class: "sub" }, d.sector ? h("a", { href: `#/sector/${encodeURIComponent(d.sector)}` }, d.sector) : "", " · ", h("a", { href: `#/compare/${encodeURIComponent(d.id)}` }, "Compare with another")), notice(d.status),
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
    h("h2", {}, "Price"), priceCard(d.prices, d.price_notes),
    h("p", {}, h("button", { type: "button", onclick: () => download(`${d.symbol}-prices.csv`, [["date", "close"], ...d.prices]) }, "Prices as CSV"), " ",
      Object.keys(d.record).length ? h("button", { type: "button", onclick: () => download(`${d.symbol}-test-forecasts.csv`, recordRows(d.record)) }, "Test forecasts as CSV") : ""),
    resultsSection(d.symbol, d.results, d.results_old), deliverySection(d.delivery),
    Object.entries(d.record).map(([n, r]) => [h("h2", {}, `${n}-day volatility: forecast against what happened`),
      card(legend("Forecast", "Actual"), chart([{ name: "forecast", values: r.forecast }, { name: "actual", values: r.actual }], r.dates, (v) => pct(v, 0)),
        h("p", { class: "dim" }, "Past test forecasts, each made without seeing its outcome. Not the live record."))]),
    h("h2", {}, "Saved forecasts (live record)"), h("div", { class: "list" }, d.forward.length ? d.forward.map((x) => h("div", { class: "filing" },
      h("strong", {}, x.date), ` · ${x.horizon}-day · said ${pct(x.prob, 0)} · `, x.above_usual == null
        ? h("span", { class: "badge" }, x.days_left == null ? "cannot be graded: that day's price is missing" : `pending, ${x.days_left} trading days left`)
        : h("span", { class: `badge ${x.above_usual === x.prob > 0.5 ? "OK" : "STALE"}` }, x.above_usual ? "was above usual" : "stayed usual or calmer"),
      x.inside_range != null && ` · price ${x.inside_range ? "stayed inside" : "went outside"} its range`))
      : h("div", { class: "empty" }, "None saved yet.")),
    d.unusual && [h("h2", {}, "How unusual is now?"), card(h("p", {}, `Volatility over the last 20 days was ${pct(d.unusual.now)} a year, higher than ${pct(d.unusual.rank, 0)} of the ${d.unusual.windows} twenty-day windows on record.`),
      chart([{ values: d.unusual.history.map((x) => x[1]) }], d.unusual.history.map((x) => x[0]), (v) => pct(v, 0)))],
    d.results_moves && [h("h2", {}, "Around past results"), h("div", { class: "grid" },
      stat("Typical 2-day move at results", `±${pct(d.results_moves.typical_results)}`, `last ${d.results_moves.events.length} results meetings`),
      stat("Typical 2-day move otherwise", `±${pct(d.results_moves.typical_any)}`, "past year")),
      h("div", { class: "list" }, d.results_moves.events.map((x) => h("div", { class: "filing" }, h("strong", {}, x.date), ` · ${x.move > 0 ? "+" : ""}${pct(x.move)}`)))],
    h("h2", {}, "Announced board meetings"), h("div", { class: "list" }, d.meetings.length ? d.meetings.map((m) =>
      h("div", { class: "filing" }, h("strong", {}, m.date), " ", m.results && h("span", { class: "badge" }, "Results"))) : h("div", { class: "empty" }, "None on record.")),
    others.length ? [h("h2", {}, `Other ${d.sector} stocks`), h("div", { class: "tiles" }, others.map((r) => h("a", { class: "card", href: `#/stock/${encodeURIComponent(r.id)}` },
      h("strong", {}, r.symbol), h("div", { class: "dim" }, `${pct(r.h5.prob_above_usual, 0)} chance of a busy week`))))] : "",
    h("h2", {}, "Latest filings"), filingList(d.filings), h("footer", {}, d.disclaimer)];
  return withJumps(parts.flat(Infinity).filter(Boolean));
}

const SHORT_NAMES = [[/^Next trading day/, "Next day"], [/^Position size/, "Position size"], [/^When in the day/, "Time of day"],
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

const filingList = (items) => h("div", { class: "list" }, items.length ? items.map((x) => h("article", { class: "filing" },
  h("strong", {}, x.symbol), " ", h("span", { class: "badge" }, x.category), " ", x.guess ? h("span", { class: "dim" }, `guessed type: ${x.guess} · `) : "", h("span", { class: "dim" }, x.date),
  h("p", {}, x.text), x.url && h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, "Open document"))) : h("div", { class: "empty" }, "No filings found."));

// Holdings stay in this browser; they are sent only to this local server to compute risk.
const holdings = new Map(storedList("holdings").filter((x) => Array.isArray(x) && x[1] > 0 && x[1] < 1e12));
const saveHoldings = () => { try { localStorage.setItem("holdings", JSON.stringify([...holdings])); } catch { /* this visit only */ } };
const rupees = (v) => `₹${Math.round(v).toLocaleString("en-IN")}`;

// Lines like "INFY, 1,00,000" or "TCS 50000"; `bySymbol` maps SYMBOL -> id. Lines it cannot read are returned, not guessed.
function parseHoldings(text, bySymbol) {
  const found = new Map(), skipped = [];
  for (const line of text.split("\n").map((l) => l.trim()).filter(Boolean)) {
    const m = line.match(/^([A-Za-z0-9&-]+)[\s,:;]+₹?\s*([\d,]+(?:\.\d+)?)$/);
    const id = m && bySymbol.get(m[1].toUpperCase()), amount = m && Number(m[2].replaceAll(",", ""));
    if (id && amount > 0 && amount < 1e12) found.set(id, (found.get(id) || 0) + amount);
    else skipped.push(line);
  }
  return { found, skipped };
}

// Watched stocks not yet held, each at the same amount; existing holdings are never changed.
const fromWatchlist = (watched, held, known, amount) => [...watched].filter((id) => known.has(id) && !held.has(id)).map((id) => [id, amount]);

async function portfolio() {
  const data = await get("/api/overview");
  const symbols = new Map(data.rows.map((r) => [r.id, r.symbol]));
  const rows = h("div", { class: "list" }), result = h("div", { "aria-live": "polite" }), lens = h("div", {});
  let latest = 0;
  const analyse = async () => {
    const mine = ++latest;
    const held = [...holdings].filter(([id]) => symbols.has(id));
    lens.replaceChildren();
    if (!held.length) return result.replaceChildren(card("Add a stock and the amount you hold to see its risk."));
    quantMix(held).then((m) => { if (mine === latest) lens.replaceChildren(...[mixSection(m, (id) => symbols.get(id) || id), m ? whatIfSection(held, symbols) : ""].flat(Infinity).filter(Boolean)); });
    const d = await get(`/api/portfolio?horizon=${state.horizon}&holdings=${encodeURIComponent(held.map(([i, a]) => `${i}:${a}`).join(","))}`);
    if (mine !== latest) return;
    if (d.status !== "OK") return result.replaceChildren(notice(d.status) || card("No forecast available."));
    result.replaceChildren(h("div", { class: "grid" },
      stat("Expected volatility (yearly)", pct(d.volatility), `usual for this mix: ${pct(d.usual_volatility)}`),
      stat(`Typical ${d.horizon}-day swing`, `±${rupees(d.typical_move)}`, `on ${rupees(d.total)}`),
      stat("Rough 1-in-10 swing", `±${rupees(d.large_move)}`, d.large_move_held ? `held ${pct(d.large_move_held, 0)} of the time in a later-period check; extremes can be far larger` : "assumes a bell curve; real extremes can be larger"),
      stat("Diversification saves", pct(d.undiversified - d.volatility), "volatility, versus moving in lockstep")),
      h("p", {}, h("button", { type: "button", class: "primary", onclick: () => download(`portfolio-risk-${d.data_date}.csv`,
        [["symbol", "money_share", "risk_share", "volatility", "mix_without_it"], ...d.parts.map((p) => [p.symbol, p.weight, p.risk_share, p.volatility, p.without]),
          [], ["total_rupees", d.total], ["mix_volatility", d.volatility], ["typical_swing_rupees", d.typical_move], ["horizon_days", d.horizon]]) }, "Export CSV")),
      h("h2", {}, "Where the risk comes from"), h("div", { class: "list" }, d.parts.map((p) => h("div", { class: "row" },
        h("strong", {}, p.symbol), meter(Math.max(0, Math.min(1, p.risk_share))), h("span", {}, `${pct(p.weight, 0)} of money`),
        h("span", { class: "dim" }, `${pct(p.volatility)} volatility`,
          p.without != null ? ` · mix without it: ${pct(p.without)}` : "")))),
      ...(d.linked.length ? [h("h2", {}, "Moves together"), h("div", { class: "list" }, d.linked.map((x) => h("div", { class: "filing" },
        h("strong", {}, `${x.a} and ${x.b}`), ` · correlation ${x.correlation.toFixed(2)} over the past year`)))] : []));
  };
  const draw = () => {
    rows.replaceChildren(...[...holdings].filter(([id]) => symbols.has(id)).map(([id, amount]) => h("div", { class: "filing holding" },
      h("strong", {}, symbols.get(id)), h("span", {}, rupees(amount)),
      h("button", { type: "button", class: "plain", onclick: () => { holdings.delete(id); saveHoldings(); draw(); } }, "Remove"))));
    analyse().catch((err) => result.replaceChildren(card(err.message)));
  };
  const pick = h("select", { "aria-label": "Stock" }, [...symbols].sort((a, b) => a[1].localeCompare(b[1])).map(([id, s]) => h("option", { value: id }, s)));
  const amount = h("input", { type: "number", min: "1", max: "999999999999", step: "any", placeholder: "Amount in ₹", "aria-label": "Amount in rupees", required: true });
  const form = h("form", { class: "controls", onsubmit: (e) => { e.preventDefault(); const v = Number(amount.value);
    if (v > 0 && v < 1e12) { holdings.set(pick.value, v); saveHoldings(); amount.value = ""; draw(); } } }, pick, amount, h("button", { class: "primary" }, "Add"));
  const seg = h("div", { class: "segmented", role: "group", "aria-label": "Horizon" }, ["5", "20"].map((n) =>
    h("button", { type: "button", "aria-pressed": state.horizon === n, onclick: (e) => { state.horizon = n;
      for (const b of seg.children) b.setAttribute("aria-pressed", b === e.target); analyse(); } }, `${n} days`)));
  const fill = h("button", { type: "button", onclick: () => {
    const added = fromWatchlist(watch, holdings, symbols, Number(amount.value) > 0 ? Number(amount.value) : 10000);
    for (const [id, value] of added) holdings.set(id, value);
    if (added.length) { saveHoldings(); draw(); }
    filled.textContent = added.length ? `${added.length} added at ${rupees(added[0][1])} each. Change any amount by adding that stock again.` : "No watched stocks left to add.";
  } }, "Add my watchlist");
  const filled = h("p", { class: "dim", role: "status" });
  const box = h("textarea", { rows: "4", "aria-label": "Holdings to import", placeholder: "One per line, e.g.\nINFY, 100000\nTCS, 50000" });
  const report = h("p", { class: "dim", role: "status" });
  const importer = h("details", {}, h("summary", {}, "Paste a list"), box, h("button", { type: "button", class: "primary", onclick: () => {
    const { found, skipped } = parseHoldings(box.value, new Map([...symbols].flatMap(([id, s]) => [[oldName(id), id], [s, id]])));
    for (const [id, amount] of found) holdings.set(id, amount); // replaces that stock's amount
    if (found.size) { saveHoldings(); draw(); }
    report.textContent = `${found.size} added.${skipped.length ? ` Not understood or not covered: ${skipped.slice(0, 5).join("; ")}` : ""}`;
  } }, "Import"), report);
  const upload = h("input", { type: "file", accept: ".csv,text/csv", "aria-label": "Broker holdings file (CSV)", onchange: async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const res = await fetch("/api/holdings/parse", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: await file.text() }) }).catch(() => null);
    const out = res?.ok ? await res.json() : null;
    e.target.value = "";
    if (!out) { report.textContent = "That file could not be read."; return; }
    const found = Object.entries(out.holdings).filter(([id]) => symbols.has(id));
    for (const [id, amount] of found) holdings.set(id, amount);
    if (found.length) { saveHoldings(); draw(); }
    report.textContent = `${found.length} read from the file.${out.unread.length ? ` ${out.unread.length} line(s) not read: ${out.unread.slice(0, 5).map((u) => `line ${u.line} (${u.why})`).join(", ")}` : ""}`;
  } });
  importer.append(h("p", { class: "dim" }, "Or choose your broker's holdings file. It is read by this app on your computer and not saved."), upload);
  draw();
  return [...header("Portfolio", "How much could your mix of stocks swing? Direction is not predicted."), notice(data.status), form, h("p", {}, fill), filled, importer, seg,
    h("h2", {}, "Holdings"), rows, result, lens, h("footer", {}, `${data.disclaimer} Amounts are saved only in this browser.`)];
}

const GUIDE = [
  ["Volatility", "How much a price swings, whichever way. A high figure means bigger moves are likely, not that the price will fall."],
  ["Chance of above-usual volatility", "The chance that the next 5 or 20 trading days swing more than this stock normally does, judged against its own past year."],
  ["Volatility (yearly)", "The expected size of swings, scaled to one year so that different periods can be compared."],
  ["9-in-10 price move", "A range meant to contain the price change about 9 times in 10. In testing it held a little less often, and shocks can go far beyond it."],
  ["Up or down", "Not predicted. Every method tried did no better than a coin flip."],
  ["Accuracy score (AUC)", "If you pick one busy period and one calm period at random, how often the model ranked the busy one higher. 0.5 is guessing."],
  ["Past tests and the forward record", "Past tests reuse history that has been examined many times. The forward record only grades forecasts saved before the outcome, so trust it more."],
  ["Missing or withheld numbers", "Forecasts are hidden when the data is out of date or the kill switch is on."],
];

async function review() {
  return reviewNodes(await get("/api/review"));
}

async function calendar() {
  return calendarNodes(await get("/api/calendar"), holdings);
}

async function guide() {
  return [h("a", { href: "#/today" }, "‹ Today"), ...header("Guide", "What the numbers mean, and what they do not"),
    h("div", { class: "list" }, GUIDE.map(([term, text]) => h("div", { class: "filing" }, h("strong", {}, term), h("p", {}, text)))),
    h("footer", {}, "Research output, not investment advice.")];
}

async function compare(pair) {
  const data = await get("/api/overview");
  const ids = data.rows.map((r) => r.id);
  const [first, second] = (pair || "").split(",");
  const chosen = [ids.includes(first) ? first : ids[0], ids.includes(second) && second !== first ? second : ids.find((i) => i !== (first || ids[0]))];
  const back = h("a", { href: "#/today" }, "‹ Today");
  if (ids.length < 2) return [back, ...header("Compare", "Two stocks side by side"), notice(data.status) || card("Not enough forecasts to compare.")];
  const picker = (i) => h("select", { "aria-label": i ? "Second stock" : "First stock", onchange: (e) => {
    const next = [...chosen]; next[i] = e.target.value; location.hash = `#/compare/${encodeURIComponent(next.join(","))}`; } },
    [...data.rows].sort((a, b) => a.symbol.localeCompare(b.symbol)).map((r) => h("option", { value: r.id, selected: r.id === chosen[i] }, r.symbol)));
  const stocks = await Promise.all(chosen.map((id) => get(`/api/stock/${encodeURIComponent(id)}`)));
  const table = await get("/api/quant/screen").catch(() => null);
  // line the two price histories up by date and start both at 100
  const maps = stocks.map((s) => new Map(s.prices));
  const dates = stocks[0].prices.map((p) => p[0]).filter((d) => maps[1].has(d));
  const series = stocks.map((s, i) => ({ name: s.symbol, values: dates.map((d) => (100 * maps[i].get(d)) / maps[i].get(dates[0])) }));
  const rows = ["5", "20"].flatMap((n) => [["chance of above-usual volatility", "prob_above_usual"], ["forecast volatility (yearly)", "forecast_vol_annualised"],
    ["usual volatility (yearly)", "usual_vol_annualised"]].map(([label, key]) => [`${n}-day ${label}`, ...stocks.map((s) => pct(s.forecasts[n]?.[key]))])
    .concat([[`${n}-day 9-in-10 price move`, ...stocks.map((s) => (s.forecasts[n] ? range(s.forecasts[n]) : "–"))],
      [`${n}-day call`, ...stocks.map((s) => (s.forecasts[n] ? strength(s.forecasts[n].prob_above_usual) : "–"))]]));
  return [back, ...header("Compare", "Two stocks side by side"), h("div", { class: "controls" }, picker(0), picker(1)),
    h("div", { class: "list" }, h("div", { class: "row head three" }, h("span", {}, ""), stocks.map((s) => h("span", {}, s.symbol))),
      rows.map(([label, a, b]) => h("div", { class: "row three" }, h("span", {}, label), h("strong", {}, a), h("strong", {}, b)))),
    dates.length > 1 ? [h("h2", {}, "Price, past year (both start at 100)"), card(legend(stocks[0].symbol, stocks[1].symbol), chart(series, dates, (v) => v.toFixed(0)))] : [],
    ...[screenSection(table)].flat(Infinity).filter(Boolean),
    h("footer", {}, data.disclaimer)];
}

// One printable page: the stocks you watch or hold, with the numbers that matter.
function settingsCard() {
  const note = h("p", { class: "dim", role: "status" }, "Your watchlist and holdings are kept only in this browser.");
  const level = h("select", { "aria-label": "Watchlist alert level", onchange: (e) => { alertAt = Number(e.target.value);
    try { localStorage.setItem("alertAt", alertAt); } catch { /* this visit only */ } } },
    [0.6, 0.7, 0.8].map((v) => h("option", { value: v, selected: v === alertAt }, `Highlight at ${v * 100}% or more`)));
  const file = h("input", { type: "file", accept: "application/json", "aria-label": "Restore from file", onchange: async (e) => {
    try {
      const saved = readSaved(await e.target.files[0].text());
      saved.watch.forEach((id) => watch.add(id)); // merge: restoring never removes what is already here
      saved.holdings.forEach(([id, amount]) => holdings.set(id, amount));
      localStorage.setItem("watch", JSON.stringify([...watch]));
      saveHoldings();
      note.textContent = `Restored ${saved.watch.length} watched and ${saved.holdings.length} holdings. Reload to see them.`;
    } catch { note.textContent = "That file could not be read."; }
  } });
  const save = h("button", { type: "button", class: "primary", onclick: () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify({ watch: [...watch], holdings: [...holdings] })], { type: "application/json" }));
    a.download = "nifty-my-list.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  } }, "Save my list to a file");
  const share = h("button", { type: "button", onclick: async () => {
    if (!watch.size) { note.textContent = "Star some stocks first."; return; }
    const link = `${location.origin}/#/shared/${encodeURIComponent([...watch].map((id) => id.slice(4)).join(","))}`;
    try { await navigator.clipboard.writeText(link); note.textContent = "Link copied. It contains your watched stocks, not your holdings."; }
    catch { note.textContent = link; }
  } }, "Copy watchlist link");
  return h("div", { class: "card noprint" }, h("div", { class: "controls" }, level, save, share, h("label", {}, "Restore: ", file)), note);
}

async function summary() {
  const data = await get("/api/overview");
  const mine = data.rows.filter((r) => watch.has(r.id) || holdings.has(r.id)).sort((a, b) => (b.h5?.prob_above_usual ?? 0) - (a.h5?.prob_above_usual ?? 0));
  const meeting = (id) => data.upcoming.find((u) => u.id === id)?.date || "–";
  const body = mine.length ? h("table", {}, h("thead", {}, h("tr", {}, ["Stock", "5-day chance", "20-day chance", "5-day 9-in-10 move", "Next meeting"].map((c) => h("th", {}, c)))),
    h("tbody", {}, mine.map((r) => h("tr", {}, [r.symbol, pct(r.h5?.prob_above_usual, 0), pct(r.h20?.prob_above_usual, 0), range(r.h5), meeting(r.id)].map((c) => h("td", {}, c))))))
    : card("Star a stock on ", h("a", { href: "#/today" }, "Today"), ", or add holdings in ", h("a", { href: "#/portfolio" }, "Portfolio"), ", to see them here.");
  return [h("a", { href: "#/today", class: "noprint" }, "‹ Today"), ...header("My summary", data.data_date ? `Market data to ${data.data_date}` : ""), notice(data.status),
    mine.length ? h("button", { type: "button", class: "primary noprint", onclick: () => print() }, "Print or save as PDF") : "", card(body), h("h2", { class: "noprint" }, "Settings and backup"), settingsCard(), h("footer", {}, data.disclaimer)];
}

const sectorRows = (rows) => [["symbol", "chance_above_usual_5d", "forecast_vol", "move_low_90", "move_high_90"],
  ...rows.filter((r) => r.h5).map((r) => [r.symbol, r.h5.prob_above_usual, r.h5.forecast_vol_annualised, r.h5.move_low_90, r.h5.move_high_90])];

async function sector(name) {
  const d = await get(`/api/sector/${encodeURIComponent(name || "")}`);
  return [h("a", { href: "#/today" }, "‹ Today"), ...header(d.sector, `${d.rows.length} index stocks`), notice(d.status),
    d.correlation != null && h("div", { class: "grid" }, stat("Move together", d.correlation.toFixed(2), "average correlation over the past year; 1 means in lockstep")),
    d.rows.some((r) => r.h5) ? h("p", {}, h("button", { type: "button", onclick: () => download(`${d.sector}-stocks.csv`, sectorRows(d.rows)) }, "Download as CSV")) : "",
    h("h2", {}, "Stocks"), h("div", { class: "list" }, h("div", { class: "row head" }, h("span", {}, "Stock"), h("span", {}, "5-day chance of above-usual volatility"),
      h("span", {}, "Volatility (yearly)"), h("span", {}, "9-in-10 move")),
      d.rows.filter((r) => r.h5).sort((a, b) => b.h5.prob_above_usual - a.h5.prob_above_usual).map((r) => h("a", { class: "row", href: `#/stock/${encodeURIComponent(r.id)}` },
        h("strong", {}, r.symbol), meter(r.h5.prob_above_usual), h("span", {}, pct(r.h5.forecast_vol_annualised)), h("span", { class: "dim" }, range(r.h5))))),
    sectorResults(d.rows), h("footer", {}, d.disclaimer)];
}

const filingRows = (items) => [["symbol", "date", "category", "text", "url"], ...items.map((x) => [x.symbol, x.date, x.category, x.text, x.url || ""])];

async function record() {
  const d = await get("/api/record");
  const counted = d.rows.filter((r) => !r.late), late = new Set(d.rows.filter((r) => r.late).map((r) => r.date)).size;
  const sum = (key) => counted.reduce((s, r) => s + (r[key] || 0), 0);
  const graded = sum("graded"), right = sum("right"), above = sum("above"), ranged = sum("ranged");
  const dates = new Set(counted.filter((r) => r.graded).map((r) => r.date)).size;
  const saved = new Set(counted.map((r) => r.date)).size; // the 60-date target (KR1.1) counts dates saved in time, graded or not
  return [h("a", { href: "#/model" }, "‹ Model"), ...header("Live record", "Forecasts saved before the outcome was known"),
    h("div", { class: "grid" }, stat("Graded so far", graded, `from ${dates} forecast date${dates === 1 ? "" : "s"}; periods overlap`),
      stat("Right call", graded ? pct(right / graded, 0) : "–", graded ? `one fixed answer would get ${pct(Math.max(above, graded - above) / graded, 0)}` : "above or not above usual"),
      stat("Inside price range", ranged ? pct(sum("inside") / ranged, 0) : "–", "target 90%"), stat("Record integrity", d.chain_ok ? "Intact" : "BROKEN", "hash chain")),
    d.rows.length ? h("p", {}, h("button", { type: "button", class: "primary", onclick: () => download("live-record.csv",
      [["data_date", "horizon_days", "stocks", "graded", "right", "ranged", "inside_range", "saved_late"], ...d.rows.map((r) => [r.date, r.horizon, r.stocks, r.graded, r.right, r.ranged, r.inside, r.late ? "yes" : "no"])]) }, "Export CSV")) : "",
    saved && saved < 60 ? h("p", { class: "dim" }, `Too early to judge: ${saved} of the 60 forecast dates needed are saved, and ${dates} have results so far.`) : "",
    late ? h("p", { class: "dim" }, `${late} date${late === 1 ? " was" : "s were"} saved after the next session had opened. ${late === 1 ? "It is" : "They are"} listed below but not counted above.`) : "",
    h("h2", {}, "By date"), h("div", { class: "list" }, d.rows.length ? d.rows.map((r) => h("div", { class: "filing" }, h("strong", {}, r.date),
      ` · ${r.horizon}-day · ${r.stocks} stocks · `, r.late ? [h("span", { class: "badge STALE" }, "saved late"), " "] : "", r.graded ? `${r.right} of ${r.graded} right${r.ranged ? `, ${r.inside} of ${r.ranged} inside their price range` : ""}` : [h("span", { class: "badge" }, "pending"), r.days_left ? ` due after ${r.days_left} more trading day${r.days_left === 1 ? "" : "s"}` : ""]))
      : h("div", { class: "empty" }, "Nothing saved yet."))];
}

const preopenNotes = { HALTED: "Withheld: the kill switch is on.", NOT_RUN: "No list for today yet. Before 09:00, run: python3 scripts/preopen_risk.py",
  LOCAL_ONLY: "The pre-open list is only available on the owner's computer." };

async function preopen() {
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

async function filings() {
  const results = h("div", { "aria-live": "polite" });
  let timer, latest = 0, query = "", category = "", limit = 30;
  const categories = await get("/api/filings/categories");
  const run = async (q, more = false) => {
    limit = more ? Math.min(100, limit + 35) : 30;
    query = q;
    const mine = ++latest;
    const items = await get(`/api/filings?limit=${limit}&q=${encodeURIComponent(q)}&category=${encodeURIComponent(category)}`);
    if (mine === latest) results.replaceChildren(items.length ? h("p", {}, h("button", { type: "button", onclick: () => download("filings.csv", filingRows(items)) }, "Download these as CSV")) : "",
      filingList(items), items.length === limit && limit < 100
      ? h("p", {}, h("button", { type: "button", class: "primary", onclick: () => run(query, true) }, "Show more"))
      : items.length === 100 ? h("p", { class: "dim" }, "Showing the newest 100. Narrow the search for older ones.") : "");
  };
  await run("");
  return [...header("Filings", "Company announcements to the exchange, newest first"), h("div", { class: "controls" },
    h("input", { type: "search", placeholder: "e.g. INFY dividend", "aria-label": "Search filings",
      oninput: (e) => { clearTimeout(timer); timer = setTimeout(() => run(e.target.value), 250); } }),
    h("select", { "aria-label": "Category", onchange: (e) => { category = e.target.value; run(query); } },
      h("option", { value: "" }, "All categories"), categories.map((c) => h("option", { value: c }, c)))), results];
}

const outcomes = { OK: "Answer checked against the filings below", ABSTAIN: "The filings found do not answer this",
  BLOCKED: "The draft answer failed the checks, so it is withheld", DEGRADED: "The language model is unavailable; showing filings only",
  EMPTY: "No matching filings", REFUSED: "This company is not covered" };

const ASK_OFF = "Question answering is off. Restart the server with: python3 scripts/serve.py --evidence --explain (needs Ollama).";
const ASK_EXAMPLES = ["What is the latest dividend record date?", "Which period did the last results cover?", "How much was the last dividend declared?"];

async function ask() {
  const data = await get("/api/overview");
  const out = h("div", { "aria-live": "polite" });
  const who = h("select", { "aria-label": "Company" }, h("option", { value: "" }, "All companies"),
    [...data.rows].sort((a, b) => a.symbol.localeCompare(b.symbol)).map((r) => h("option", { value: r.id }, r.symbol)));
  const question = h("input", { type: "search", placeholder: "e.g. What is the latest dividend record date?", "aria-label": "Question",
    minlength: "2", maxlength: "300", required: true });
  const button = h("button", { class: "primary" }, "Ask");
  const form = h("form", { class: "controls ask", onsubmit: async (e) => {
    e.preventDefault();
    if (button.disabled || question.value.trim().length < 2) return;
    button.disabled = true;
    out.replaceChildren(card("Reading the filings… a local model can take up to a minute."));
    try {
      const res = await fetch("/v3/explain", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: question.value.trim(), instrument_id: who.value || null }) });
      if (res.status === 404 || res.status === 405) {
        out.replaceChildren(card(ASK_OFF));
      } else if (!res.ok) {
        out.replaceChildren(card(`The server returned ${res.status}.`));
      } else {
        const d = await res.json();
        // Same order as the model saw them (newest first, documents/llm.py), so "[1]" in the answer is source [1] here.
        const items = [...(d.evidence?.pack?.evidence_items || [])].sort((a, b) => String(b.publication_time).localeCompare(String(a.publication_time)));
        out.replaceChildren(h("div", { class: "card" }, h("span", { class: `badge ${d.status === "OK" ? "OK" : "STALE"}` }, outcomes[d.status] || d.status),
          d.answer && h("p", { class: "answer" }, d.answer), d.answer_source === "digest" && h("p", { class: "dim" }, "Summary assembled from the filings, not written by the model.")),
          items.length ? h("h2", {}, "Sources") : "",
          items.length ? h("div", { class: "list" }, items.map((x, i) => h("article", { class: "filing" }, h("strong", {}, `[${i + 1}] ${x.instrument_id.split(":")[1]}`), " ",
            h("span", { class: "badge" }, x.category), " ", h("span", { class: "dim" }, String(x.publication_time).slice(0, 10)), h("p", {}, x.claim_span.slice(0, 400))))) : "");
      }
    } catch { out.replaceChildren(card("The server cannot be reached.")); }
    button.disabled = false;
  } }, who, question, button);
  // Say it is off before anyone types: the route answers 404 when the server was started without it.
  const off = await fetch("/v3/explain").then((r) => r.status === 404, () => false);
  if (off) { button.disabled = question.disabled = who.disabled = true; out.replaceChildren(card(ASK_OFF, " The ", h("a", { href: "#/filings" }, "Filings search"), " works without it.")); }
  const examples = off ? "" : h("div", { class: "controls" }, ASK_EXAMPLES.map((text) => h("button", { type: "button", onclick: () => { question.value = text; (who.value ? question : who).focus(); } }, text)),
    h("span", { class: "dim" }, "These examples are about one company: choose it first."));
  return [...header("Ask", "Questions answered only from company filings, by a model running on this computer"), form, examples, out,
    h("footer", {}, "Checks confirm the answer is supported by the filings shown; they cannot guarantee it is complete. Read the source before acting.")];
}

// Past year replayed with the live forecasting code: a back-test, not the forward record.
function recentTest(recent) {
  if (!recent) return "";
  return Object.entries(recent).map(([n, r]) => [h("h2", {}, `Last year replayed: ${n}-day forecasts`),
    h("p", { class: "dim" }, `${r.n.toLocaleString("en-IN")} forecasts dated ${r.first} to ${r.last}, each made from data available on its day and graded on real prices.`),
    h("div", { class: "grid" }, stat("Right call", pct(r.accuracy), `always guessing the commoner outcome: ${pct(r.always_same_accuracy)}`),
      stat("Ranking score (AUC)", r.auc.toFixed(3), `simple rule: ${r.auc_persistence.toFixed(3)}`),
      stat("Strong calls right", pct(r.confident_accuracy), `${r.confident_n.toLocaleString("en-IN")} calls of 70% or more either way`),
      stat("Price range held", pct(r.coverage_90), r.coverage_90 < 0.88 ? "below the 90% target" : "target 90%")),
    h("details", {}, h("summary", {}, "Month by month"), h("div", { class: "list" },
      h("div", { class: "row head" }, h("span", {}, "Month"), h("span", {}, "Right call"), h("span", {}, "Range held"), h("span", {}, "Cases")),
      r.months.map((m) => h("div", { class: "row" }, h("strong", {}, m.month), meter(m.accuracy), h("span", {}, pct(m.coverage_90, 0)), h("span", { class: "dim" }, m.n)))))]);
}

async function model() {
  const d = await get("/api/model");
  const last = d.rounds.at(-1);
  return [...header("Model", "How well it works, and what was tried"), h("p", {}, h("a", { href: "#/record" }, "See the live record")),
    h("div", { class: "grid" }, stat("5-day accuracy score (AUC)", last.h5.toFixed(3), "0.5 is a coin flip, 1.0 is perfect"),
      stat("20-day accuracy score (AUC)", last.h20.toFixed(3), "Past data, examined many times"), stat("Up or down", d.direction_auc.toFixed(2), "No better than chance")),
    recentTest(d.recent),
    promiseSection(d.promises),
    h("h2", {}, "Progress"), card(legend("5-day", "20-day"),
      chart([{ name: "5-day", values: d.rounds.map((r) => r.h5) }, { name: "20-day", values: d.rounds.map((r) => r.h20) }], d.rounds.map((r) => r.label), (v) => v.toFixed(3))),
    Object.entries(d.reliability).map(([n, rows]) => [h("h2", {}, `${n}-day: when it said this, how often it happened`),
      h("div", { class: "list" }, h("div", { class: "row head" }, h("span", {}, "Model said"), h("span", {}, "Actually happened"), h("span", {}, "Cases")),
        rows.map((r) => h("div", { class: "row" }, h("strong", {}, pct(r.said, 0)), meter(r.happened), h("span", { class: "dim" }, r.n.toLocaleString("en-IN")))))]),
    h("h2", {}, "Price-range reliability"), h("div", { class: "grid" }, Object.entries(d.ranges).filter(([, v]) => v).map(([n, v]) =>
      stat(`${n}-day ranges held`, pct(v.coverage_90), "target 90%"))),
    h("h2", {}, "Tried and rejected"), h("div", { class: "list" }, d.rejected.map((t) => h("div", { class: "filing" }, t))),
    h("footer", {}, "The forward record, built from new data only, is the real test.")];
}

function refreshCard() {
  const status = h("p", { class: "dim" }, "Fetches the latest prices and filings dates, then rebuilds the forecasts. Takes a few minutes.");
  const button = h("button", { class: "primary", type: "button" }, "Refresh data now");
  const follow = async () => {
    const s = await get("/api/refresh").catch(() => null);
    if (!button.isConnected) return;
    if (!s) { status.textContent = "Lost contact with the server."; button.disabled = false; return; }
    button.disabled = s.running;
    if (s.running) { status.textContent = "Refreshing…"; setTimeout(follow, 3000); }
    else if (s.ok != null) status.textContent = s.ok ? "Done. Open Today to see the new forecasts." : `Refresh failed: ${s.message}`;
  };
  button.addEventListener("click", async () => {
    button.disabled = true;
    const res = await fetch("/api/refresh", { method: "POST", headers: { "X-Requested-With": "nifty-web" } }).catch(() => null);
    if (!res || (!res.ok && res.status !== 409)) { status.textContent = "Could not start the refresh."; button.disabled = false; return; }
    setTimeout(follow, 500);
  });
  setTimeout(follow, 0);
  return card(button, status);
}

async function system() {
  const d = await get("/api/system");
  return [...header("System", "Health and records"),
    h("div", { class: "grid" }, h("div", { class: "card stat" }, h("small", {}, "Serving state"), h("b", {}, h("span", { class: `badge ${d.health.state}` }, d.health.state)),
      h("small", {}, (d.health.reasons || []).join("; ") || "No active alerts")),
      stat("Forecasts", d.forecast_status, ""), stat("Audit log", d.audit_ok ? "Intact" : "BROKEN", `${d.audit_entries} entries`)),
    h("h2", {}, "Appearance"), h("div", { class: "controls" }, appearance()),
    h("h2", {}, "Data sources"), h("div", { class: "list" }, d.sources.map((s) => h("div", { class: "filing" },
      h("strong", {}, s.source), " ", h("span", { class: `badge ${s.late ? "STALE" : "OK"}` }, s.newest == null ? "missing" : s.late ? "behind" : "current"),
      h("div", { class: "dim" }, s.newest == null ? `Get it with: ${s.refresh_with}` : `newest ${s.newest}, ${s.age_days} day${s.age_days === 1 ? "" : "s"} ago${s.behind?.length ? ` · ${s.behind.length} stocks older than that: ${s.behind.join(", ")}` : ""}${s.late ? ` · update with: ${s.refresh_with}` : ""}`)))),
    h("h2", {}, "Oddities in recent prices"), d.anomalies == null ? h("p", { class: "dim" }, "Could not read the price store.")
      : h("div", { class: "card" }, h("p", {}, d.anomalies.length ? `${d.anomalies.length} in the last 30 sessions` : "None in the last 30 sessions"),
        d.anomalies.slice(0, 8).map((x) => h("div", { class: "dim" }, `${x.date} · ${x.stock.split(":").pop()} · ${x.kind}`))),
    d.missed.length ? h("div", { class: "card notice" }, `No forecast was saved for ${d.missed.length} trading day${d.missed.length === 1 ? "" : "s"}: ${d.missed.join(", ")}. Gaps cannot be filled afterwards.`) : "",
    h("h2", {}, "Update"), refreshCard(),
    d.runs.length ? h("div", { class: "list" }, d.runs.map((r) => h("div", { class: "filing" }, h("span", { class: `badge ${r.ok ? "OK" : "RED"}` }, r.ok ? "ok" : "failed"),
      ` ${r.started.replace("T", " ")}`, r.failed.length ? h("span", { class: "dim" }, ` · ${r.failed.join(", ")}`) : ""))) : h("p", { class: "dim" }, "No refresh has been logged yet."),
    h("h2", {}, "Recent activity"), h("div", { class: "list" }, d.recent.length ? d.recent.map((e) => h("div", { class: "filing" },
      h("strong", {}, e.kind.replaceAll("_", " ")), h("span", { class: "dim" }, ` · ${new Date(`${e.time}Z`).toLocaleString("en-IN")}`))) : h("div", { class: "empty" }, "Nothing logged yet.")),
    h("h2", {}, "Forward records"), h("div", { class: "list" }, Object.entries(d.ledger_entries).map(([k, v]) =>
      h("div", { class: "filing" }, h("strong", {}, k.replaceAll("_", " ")), ` · ${v} entries`))),
    h("p", {}, h("a", { href: "/api/backup", download: "" }, "Download a backup of these records")),
    h("h2", {}, "Forward scorecard"), Object.keys(d.scorecard).length ? h("div", { class: "grid" }, Object.entries(d.scorecard).map(([n, s]) =>
      stat(`${n}-day, new data only`, s.auc == null ? "–" : s.auc.toFixed(3),
        `AUC (0.5 is chance) · ${pct(s.accuracy, 0)} right of ${s.n} from ${s.dates || 1} date${(s.dates || 1) === 1 ? "" : "s"}${s.coverage_90 == null ? "" : ` · ${pct(s.coverage_90, 0)} in range`}`)))
      : card("No forecast has matured yet. Scores appear once each forecast's horizon has passed."),
    h("p", {}, h("a", { href: "#/record" }, "Compare with the baseline on the live record"))];
}

// Meetings from today onward, grouped by date (a hosted snapshot can be a few days old).
function byDate(items, from) {
  const days = new Map();
  for (const u of [...items].sort((a, b) => a.date.localeCompare(b.date) || a.symbol.localeCompare(b.symbol)))
    if (u.date >= from) days.set(u.date, [...(days.get(u.date) || []), u]);
  return [...days];
}

async function meetings() {
  const data = await get("/api/overview");
  const days = byDate(data.upcoming, new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" }));
  return [h("a", { href: "#/today" }, "‹ Today"), ...header("Meetings", "Announced board meetings, next 30 days"), notice(data.status),
    ...(days.length ? days.flatMap(([date, list]) => [h("h2", {}, new Date(`${date}T00:00:00`).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" })),
      h("div", { class: "tiles" }, list.map((u) => h("a", { class: "card", href: `#/stock/${encodeURIComponent(u.id)}` }, h("strong", {}, u.symbol),
        h("div", { class: "dim" }, u.results ? "Results" : "Board meeting"))))]) : [card("No announced meetings.")]),
    h("footer", {}, "Only meetings the companies have already announced.")];
}

// A watchlist sent as a link: only stocks the app knows are shown, and nothing is saved until asked.
const sharedIds = (arg, known) => [...new Set((arg || "").split(","))].map((x) => `NSE:${x}`).filter((id) => known.includes(id)).slice(0, 50);

async function shared(arg) {
  const data = await get("/api/overview");
  const ids = sharedIds(arg, data.rows.map((r) => r.id));
  const rows = data.rows.filter((r) => ids.includes(r.id));
  const note = h("p", { class: "dim", role: "status" });
  const add = h("button", { type: "button", class: "primary", onclick: () => {
    ids.forEach((id) => watch.add(id));
    try { localStorage.setItem("watch", JSON.stringify([...watch])); note.textContent = "Added to your watchlist."; }
    catch { note.textContent = "This browser would not save the list."; }
  } }, "Add all to my watchlist");
  return [h("a", { href: "#/today" }, "‹ Today"), ...header("Shared list", "A watchlist someone sent you"), notice(data.status),
    ...(rows.length ? [h("div", { class: "tiles" }, rows.map((r) => h("a", { class: "card", href: `#/stock/${encodeURIComponent(r.id)}` }, h("strong", {}, r.symbol),
      h("div", { class: "dim" }, `${pct(r.h5?.prob_above_usual, 0)} chance of a busy week`)))), add, note] : [card("No known stocks in this link.")]),
    h("footer", {}, data.disclaimer)];
}

const intraday = async (...args) => (await import("./intraday.js")).intraday(...args);   // loaded on use: the public copy leaves this file out (D-010)
const routes = { markets, m500, intraday, preopen, record, review, calendar, shared, meetings, today, portfolio, filings, ask, guide, compare, summary, sector, model, system, stock };
// A hand-edited or truncated address must give "not found", not a JavaScript error message.
const safeDecode = (s) => { try { return decodeURIComponent(s); } catch { return s; } };
let visit = 0;
// An unreachable server is usually just not started yet: look again every 5 seconds while the error is showing.
function retryWhenReachable(mine) {
  setTimeout(async () => {
    if (mine !== visit) return;
    try { if ((await fetch("/api/overview", { cache: "no-store" })).ok) return route(); } catch { /* still down */ }
    retryWhenReachable(mine);
  }, 5000);
}

async function route() {
  const [, name = "today", arg] = location.hash.split("/");
  const page = routes[name] || today;
  const mine = ++visit;
  for (const a of document.querySelectorAll("nav a")) {
    const on = a.hash === `#/${name === "record" ? "model" : ["preopen", "stock", "markets", "m500", "intraday", "shared", "meetings", "guide", "review", "calendar", "compare", "summary", "sector"].includes(name) ? "today" : name}`;
    on ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current");
  }
  let content, offline = false;
  const slow = setTimeout(() => { if (mine === visit) view.replaceChildren(h("p", { class: "empty", role: "status" }, "Loading…")); }, 300);
  const stuck = setTimeout(() => { if (mine === visit) view.replaceChildren(h("p", { class: "empty", role: "status" }, "Still loading. The connection is slow."),
    h("p", {}, h("button", { type: "button", class: "primary", onclick: () => route() }, "Try again"))); }, 8000);
  try { content = await page(arg && safeDecode(arg)); }
  catch (err) { offline = err instanceof TypeError; content = [h("h1", {}, "Page not available"), card(h("strong", {}, "Could not load this page. "), navigator.onLine === false || err instanceof TypeError ? "The app's server on this computer is not running. Double-click Nifty Analyser.command in the project folder; this page reloads by itself once it is up." : err.message, h("p", {}, h("button", { type: "button", class: "primary", onclick: () => route() }, "Try again")))]; }
  clearTimeout(slow);
  clearTimeout(stuck);
  if (mine !== visit) return;
  if (offline) retryWhenReachable(mine);
  view.replaceChildren(...content.flat(Infinity).filter(Boolean));
  window.scrollTo(0, 0);
  const title = view.querySelector("h1")?.textContent;
  document.title = title ? `${title} · Nifty Analyser` : "Nifty Analyser";
  if (visit > 1) view.focus({ preventScroll: true }); // screen readers and keyboards move to the new page
}
addEventListener("hashchange", route);
document.querySelector(".skip").addEventListener("click", (e) => { e.preventDefault(); view.focus(); });
// A tab left open (or the home-screen app resumed) should not keep showing old numbers.
let hiddenAt = null;
addEventListener("visibilitychange", () => {
  if (document.hidden) hiddenAt = Date.now();
  else if (hiddenAt && Date.now() - hiddenAt > 10 * 60 * 1000 && !view.querySelector("input:not([type=search]), textarea")) route();
});
navigator.serviceWorker?.register("/sw.js").catch(() => { /* the app works without it */ });
addEventListener("keydown", (e) => { // "/" focuses search, as on Apple's web apps
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); switcher().catch(() => {}); return; }
  if (e.key === "?" && !e.target.closest?.("input, textarea, select")) { e.preventDefault(); shortcutHelp(); return; }
  const box = view.querySelector("input[type=search]");
  if (e.key === "/" && box && document.activeElement !== box) { e.preventDefault(); box.focus(); }
});
fetch("/api/opened", { method: "POST", headers: { "X-Requested-With": "nifty-web" } }).catch(() => { /* counting is optional */ });
route();
