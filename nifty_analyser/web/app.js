// All text from the server is added with textContent (never innerHTML): filing text is untrusted.
import { pct, h, card, chart, meter, range, download, BUSY, header, csvHead, reportButton } from "./ui.js";
import { markets, m500 } from "./market500.js";
import { flowsSection, reportedSection, shortcutHelp } from "./company.js";
import { reviewNodes } from "./review.js";
import { calendarNodes, comingBlock, outsideNote } from "./calendar.js";
import { portfolio as workbench, report as mixReport, holdings, saveHoldings, rupees } from "./portfolio.js";
import { guidePage } from "./guide.js";
import { recentStocks, oldName, renamed, watch, star, readNotes, writeNote, flag, setFlag, firstSteps, sinceLast, lastDataLine, readGroups, saveGroups, moveToGroup, notice, get, strength, filingList, companyNames } from "./common.js";
import { stock } from "./stock.js";
import { compare, sector, preopen, meetings, shared, myWatch, widerStocks, signed } from "./lists.js";
import { filings, ask } from "./filings.js";
import { record, model } from "./model.js";
import { system } from "./system.js";

const view = document.getElementById("view");
const state = { horizon: "5", query: "", sort: "prob", only: "all", group: "" };

let alertAt = (() => { try { return Number(localStorage.getItem("alertAt")) || 0.7; } catch { return 0.7; } })();

const KEPT = ["theme", "textSize", "alertAt", "longTerm", "view", "searches", "desk.pins", "recentStocks"];

// A restored file is untrusted input: keep only well-formed ids and positive amounts.
function readSaved(text) {
  const data = JSON.parse(text), ok = (id) => typeof id === "string" && /^NSE:[A-Z0-9&-]+$/.test(id);
  const notes = Object.fromEntries(Object.entries(data.notes && typeof data.notes === "object" ? data.notes : {})
    .filter(([id, text]) => ok(id) && typeof text === "string" && text.trim()).map(([id, text]) => [id, text.slice(0, 500)]));
  const groups = Object.fromEntries(Object.entries(data.groups && typeof data.groups === "object" ? data.groups : {}).slice(0, 8)
    .map(([name, ids]) => [name.slice(0, 30), (Array.isArray(ids) ? ids : []).filter(ok)]).filter(([name, ids]) => name && ids.length));
  // Choices and saved searches: only these keys, each only in a shape the app itself writes.
  const json = (v) => { try { return JSON.parse(v); } catch { return null; } };
  const rules = { theme: (v) => ["auto", "light", "dark"].includes(v), textSize: (v) => ["normal", "large", "larger"].includes(v),
    alertAt: (v) => ["0.6", "0.7", "0.8"].includes(v), longTerm: (v) => v === "0" || v === "1",
    view: (v) => Object.values(json(v) || [0]).every((x) => typeof x === "string" && x.length <= 30),
    searches: (v) => Array.isArray(json(v)) && json(v).every((x) => typeof x?.name === "string" && typeof x.q === "string"),
    recentStocks: (v) => Array.isArray(json(v)) && json(v).every((x) => typeof x === "string" && /^NSE:[A-Z0-9&-]+$/.test(x)),
    "desk.pins": (v) => Array.isArray(json(v)) && json(v).every((x) => typeof x === "string" && x.length <= 60) };
  const settings = Object.fromEntries(Object.entries(rules).map(([k, fine]) => [k, data.settings?.[k], fine])
    .filter(([, v, fine]) => typeof v === "string" && v.length <= 20000 && fine(v)).map(([k, v]) => [k, v]));
  return {
    ...(Object.keys(settings).length ? { settings } : {}),
    ...(Object.keys(groups).length ? { groups } : {}),
    ...(Object.keys(notes).length ? { notes } : {}),
    watch: (Array.isArray(data.watch) ? data.watch : []).filter(ok),
    holdings: (Array.isArray(data.holdings) ? data.holdings : []).filter((x) => Array.isArray(x) && ok(x[0]) && Number.isFinite(x[1]) && x[1] > 0 && x[1] < 1e12).map((x) => [x[0], x[1]]),
  };
}

// Board choices persist; anything unexpected in storage is ignored.
try {
  const saved = JSON.parse(localStorage.getItem("view")) || {};
  if (["5", "20"].includes(saved.horizon)) state.horizon = saved.horizon;
  if (["prob", "calm", "jump", "vol", "name"].includes(saved.sort)) state.sort = saved.sort;
  if (["all", "watch"].includes(saved.only)) state.only = saved.only;
  if (typeof saved.group === "string") state.group = saved.group.slice(0, 30);
} catch { /* defaults */ }
const remember = () => { try { localStorage.setItem("view", JSON.stringify({ horizon: state.horizon, sort: state.sort, only: state.only, group: state.group })); } catch { /* this visit only */ } };


const mood = (m) => m ? [h("h2", {}, "Market mood"), h("details", { class: "card" },
  h("summary", {}, `India VIX ${m.vix} on ${m.date}: as high as or higher than ${pct(m.rank, 0)} of days in the past year`),
  chart([{ values: m.history.map((x) => x[1]) }], m.history.map((x) => x[0]), (v) => v.toFixed(1)),
  h("p", { class: "dim" }, "VIX reflects how much the options market expects the Nifty to swing. It says nothing about direction."))] : [];

// "jump" ranks by forecast volatility relative to the stock's own usual level.
const sorters = (key) => ({ prob: (a, b) => b[key].prob_above_usual - a[key].prob_above_usual,
  calm: (a, b) => a[key].prob_above_usual - b[key].prob_above_usual,
  jump: (a, b) => b[key].forecast_vol_annualised / b[key].usual_vol_annualised - a[key].forecast_vol_annualised / a[key].usual_vol_annualised,
  vol: (a, b) => b[key].forecast_vol_annualised - a[key].forecast_vol_annualised, name: (a, b) => a.symbol.localeCompare(b.symbol) });

// Links back to the stocks just looked at; nothing until one has been opened.
function recentRow(rows) {
  const seen = recentStocks().map((id) => rows.find((r) => r.id === id)).filter(Boolean);
  return seen.length ? h("p", { class: "links", "aria-label": "Recently viewed" }, h("span", { class: "dim" }, "Recently viewed "),
    seen.map((r) => h("a", { href: `#/stock/${encodeURIComponent(r.id)}` }, r.symbol))) : "";
}

async function today() {
  const data = await get("/api/overview"), company = await companyNames();
  if (data.data_date) setFlag("lastData", JSON.stringify({ to: data.data_date, on: new Date().toLocaleDateString("en-CA") }));
  const list = h("div", { class: "list" });
  const count = h("p", { class: "dim", "aria-live": "polite" });
  const draw = () => {
    remember();
    const key = `h${state.horizon}`;
    const q = state.query.trim().toLowerCase();
    const groups_ = readGroups(), inGroup = Object.hasOwn(groups_, state.group) ? groups_[state.group] : null;
    groupPick.hidden = state.only !== "watch" || !Object.keys(groups_).length;
    const rows = data.rows.filter((r) => r[key] && `${r.symbol} ${oldName(r.id)} ${(r.aliases || []).join(" ")} ${r.sector || ""} ${company[r.symbol] || ""}`.toLowerCase().includes(q) && (state.only === "all" || (watch.has(r.id) && (!inGroup || inGroup.includes(r.id)))));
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
    // "Watchlist" means my names everywhere on this page: watched or held.
    const mine = (x) => state.only === "all" || watch.has(x.id) || holdings.has(x.id);
    const meetings = data.upcoming.filter(mine);
    coming.replaceChildren(...[data.upcoming.length ? [h("h2", {}, "Announced meetings, next 30 days"), meetings.length ? h("div", { class: "tiles" }, meetings.map((u) =>
      h("a", { class: "card", href: `#/stock/${encodeURIComponent(u.id)}` }, h("strong", {}, u.symbol),
        h("div", { class: "dim" }, `${u.date}${u.results ? " · Results" : ""}`)))) : card("None announced for your names.")] : [],
      reportedSection((data.reported || []).filter(mine))].flat(Infinity).filter(Boolean));
    const c = data.changes[state.horizon], changed = (c?.rows || []).filter(mine);
    moved.replaceChildren(...(changed.length ? [h("h2", {}, `Biggest changes since ${c.since}`), h("div", { class: "tiles" }, changed.map((m) =>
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
  const sectors = h("div", { class: "tiles" }), moved = h("div"), coming = h("div"), board = h("h2", { tabindex: "-1" }, "All stocks");
  const which = h("div", { class: "segmented", role: "group", "aria-label": "Show" }, [["all", "All"], ["watch", "Watchlist"]].map(([v, t]) =>
    h("button", { "data-w": v, type: "button", onclick: () => { state.only = v; draw(); } }, t)));
  const groupPick = h("select", { "aria-label": "Watchlist group", onchange: (e) => { state.group = e.target.value; draw(); } },
    h("option", { value: "" }, "Every group"), Object.keys(readGroups()).map((n) => h("option", { value: n, selected: n === state.group }, n)));
  const seg = h("div", { class: "segmented", role: "group", "aria-label": "Horizon" }, ["5", "20"].map((n) =>
    h("button", { "data-h": n, onclick: () => { state.horizon = n; draw(); } }, `${n} days`)));
  const sort = h("select", { "aria-label": "Sort by", onchange: (e) => { state.sort = e.target.value; draw(); } },
    [["prob", "Highest chance"], ["calm", "Lowest chance"], ["jump", "Furthest above own usual"], ["vol", "Most volatile"], ["name", "Name"]].map(([v, t]) => h("option", { value: v, selected: state.sort === v }, t)));
  const search = h("input", { type: "search", placeholder: "Search stock, company or sector", value: state.query, "aria-label": "Search",
    oninput: (e) => { state.query = e.target.value; draw(); } });
  const scored = data.rows.filter((r) => r.h5), high = scored.filter((r) => r.h5.prob_above_usual >= BUSY).length;
  const parts = [...header("Today", data.data_date ? `Market data to ${data.data_date}` : "Waiting for data"),
    h("div", { class: "today-links" },
      h("h2", {}, "The market"), h("p", { class: "links" }, h("a", { href: "#/preopen" }, "Before the open"), h("a", { href: "#/meetings" }, "Meetings calendar"), h("a", { href: "#/markets" }, "Nifty 500"), h("a", { href: "#/review" }, "Past week"), h("a", { href: "#/calendar" }, "Calendar"), ""),
      h("h2", {}, "Yours and help"), h("p", { class: "links" }, h("a", { href: "#/summary" }, "My printable summary"), h("a", { href: "#/guide" }, "What do these numbers mean?"))),
    beforeTrade(), recentRow(data.rows), notice(data.status)];
  // Watched stocks worth a look: a high chance of a busy spell, or a meeting already announced.
  const watchlist = () => {
    const notes = readNotes();
    const hits = data.rows.filter((r) => watch.has(r.id)).map((r) => ({ r, chance: r.h5?.prob_above_usual, meeting: data.upcoming.find((u) => u.id === r.id) }))
      .filter((x) => x.chance >= alertAt || x.meeting || notes[x.r.id]);
    return hits.length ? [h("h2", {}, "On your watchlist"), h("div", { class: "tiles" }, hits.map(({ r, chance, meeting }) =>
      h("a", { class: "card", href: `#/stock/${encodeURIComponent(r.id)}` }, h("strong", {}, r.symbol),
        h("div", { class: "dim" }, [chance >= alertAt ? `${pct(chance, 0)} chance of a busy week` : "", meeting ? `meeting ${meeting.date}` : ""].filter(Boolean).join(" · ")),
        notes[r.id] ? h("div", {}, `Your note: ${notes[r.id]}`) : "")))] : [];
  };
  const ready = h("div");
  get("/api/journal").then((j) => { const n = j.entries.filter((e) => e.due && e.came_true == null).length; // no journal in the published copy
    if (n) ready.replaceChildren(h("a", { class: "card notice", href: "#/journal" }, `${n} journal ${n === 1 ? "entry" : "entries"} ready to mark`));
  }).catch(() => {});
  const crossed = h("div");
  get("/api/limits").then((d) => { const hit = d.rules.filter((_, i) => d.now[i].crossed); // the published copy has no limits
    if (hit.length) crossed.replaceChildren(h("a", { class: "card notice", href: "#/limits" }, "Past your limit: ",
      hit.map((r) => `${r.id.replace("NSE:", "")} ${d.measures[r.measure]} ${"above" in r ? "above" : "below"} ${r.above ?? r.below}`).join("; ")));
  }).catch(() => {});
  const news = h("div"), dated = h("div"), names = new Set([...watch, ...holdings.keys()]);
  if (names.size) // the published copy has no calendar: the block then stays away
    get("/api/calendar?days=15").then((c) => dated.replaceChildren(...comingBlock(c.events, names, c.as_of, outsideNote(watch, data.rows)))).catch(() => {});
  if (names.size) { // loaded after the page so it never delays the board
    get(`/api/filings?limit=6&instrument=${encodeURIComponent([...names].join(","))}`).then((items) => {
      if (items.length) news.replaceChildren(h("h2", {}, "Latest filings from your watchlist and holdings"), filingList(items));
    }).catch(() => { /* the board works without it */ });
  }
  if (data.stale) { // same rule as the banner: weekends and known holidays do not count
    parts.push(h("div", { class: "card notice" }, `These figures use data from ${data.age_days} days ago. `, h("a", { href: "#/system" }, "Refresh on the System page")));
  }
  if (data.rows.length) {
    parts.push(h("div", { class: "card hero" }, h("b", {}, scored.length ? `${high} of ${scored.length}` : "No forecasts yet"),
      h("p", {}, scored.length ? `stocks have a ${pct(BUSY, 0)} or higher chance of a busier week than usual.` : "Forecasts appear here once the daily refresh has run."),
      h("p", { class: "dim" }, "Size of moves only. Up or down is not predictable here.")),
      firstRun(), sinceCard(data.data_date), ready, crossed, watchlist(), news, board, h("div", { class: "controls" }, seg, which, groupPick, search, sort, h("button", { type: "button", onclick: () => download(`volatility-${data.data_date}.csv`,
        [["symbol", "sector", "horizon_days", "prob_above_usual", "forecast_vol", "usual_vol", "move_low_90", "move_high_90", "data_date"],
          ...data.rows.flatMap((r) => ["5", "20"].filter((n) => r[`h${n}`]).map((n) => { const f = r[`h${n}`]; return [r.symbol, r.sector, Number(n),
            f.prob_above_usual, f.forecast_vol_annualised, f.usual_vol_annualised, f.move_low_90, f.move_high_90, data.data_date]; }))], csvHead("Model forecasts from NSE prices", data.data_date)) }, "Export CSV")), count, list, moved, h("h2", {}, "By sector"), sectors,
      dated, coming, flowsSection(data.flows), mood(data.market));
    draw();
  }
  parts.push(h("footer", {}, data.disclaimer));
  return parts;
}

function firstRun() {
  const steps = firstSteps({ firstRun: flag("firstRun"), seenGuide: flag("seenGuide"), backupSaved: flag("backupSaved") }, watch.size, holdings.size);
  if (!steps) return "";
  setFlag("firstRun", "shown");
  const box = h("section", { class: "card", "aria-label": "Getting started" }, h("h2", {}, "Getting started"),
    steps.map(([label, done, to]) => h("p", {}, h("a", { href: to }, label), " ", h("span", { class: "badge" }, done ? "Done" : "To do"))),
    h("button", { type: "button", onclick: () => { setFlag("firstRun", "done"); box.remove(); } }, "Dismiss"));
  return box;
}

// Filled in after the page, so it never delays it. Without both lists nothing is compared or stored.
function sinceCard(dataDate) {
  const box = h("div"), names = new Set([...watch, ...holdings.keys()]);
  if (!names.size) return box;
  Promise.all([get(`/api/filings?limit=100&instrument=${encodeURIComponent([...names].join(","))}`), get("/api/calendar")]).then(([filings, calendar]) => {
    let seen = null;
    try { seen = JSON.parse(flag("lastVisit")); } catch { /* treated as a first visit */ }
    const { now, lines } = sinceLast(seen, dataDate, filings, calendar.events.filter((e) => names.has(e.id)));
    setFlag("lastVisit", JSON.stringify(now));
    if (lines.length) box.replaceChildren(h("section", { class: "card", "aria-label": "Since your last visit" }, h("h2", {}, "Since your last visit"), lines.map((t) => h("p", {}, t))));
  }).catch(() => { /* the public copy has no calendar; the board works without this */ });
  return box;
}

// The desk's block on Today: filled when the local desk answers, absent otherwise (the published copy has none).
function beforeTrade() {
  const box = h("div", {});
  import("./today_desk.js").then((m) => m.fill(box)).catch(() => { /* no desk here */ });
  return box;
}

// Cmd-K / Ctrl-K: jump to a stock or a page from anywhere. Arrows choose, Enter opens.
const JUMP_PAGES = [["Today", "today"], ["Portfolio", "portfolio"], ["Filings", "filings"], ["Ask", "ask"], ["Model", "model"], ["System", "system"],
  ["Calendar", "calendar"], ["Nifty 500", "markets"], ["Week in review", "week500"], ["Market history", "history500"], ["My summary", "summary"], ["My watchlist", "watch"],
  ["Guide", "guide"], ["Past week", "review"], ["Meetings", "meetings"], ["Before the open", "preopen"], ["Live record", "record"], ["Decision journal", "journal"]];
// Nifty 50 first (by symbol or an old name), then the rest of the 500, then pages whose name contains the text.
export function jumpMatches(typed, rows, wider, pages, renames = {}, limit = 8, recent = [], names = {}) {
  const q = typed.trim().toLowerCase();
  const starts = (name) => name.toLowerCase().startsWith(q);
  const called = (symbol) => q.length >= 3 && ` ${(names[symbol] || "").toLowerCase()}`.includes(` ${q}`);
  const near = rows.filter((r) => [r.symbol, oldName(r.id), ...(r.aliases || [])].some(starts) || called(r.symbol));
  const taken = new Set(rows.map((r) => r.symbol));
  const gone = q.length < 3 ? [] : Object.keys(renames).filter(starts).map((old) => renamed(old, renames, rows, wider)).filter(Boolean);
  const moved = new Set(gone.map((x) => x.symbol));
  if (!q) near.sort((a, b) => (recent.indexOf(a.id) + 1 || 99) - (recent.indexOf(b.id) + 1 || 99));   // nothing typed: those just viewed come first
  return [...near.filter((r) => !moved.has(r.symbol)).map((r) => [r.symbol, `#/stock/${encodeURIComponent(r.id)}`]),
    ...gone.map((x) => [`${x.symbol} (${x.line})`, x.to]),
    ...(q ? wider.filter((s) => !taken.has(s) && (starts(s) || called(s))).map((s) => [`${s} (Nifty 500)`, `#/m500/${encodeURIComponent(s)}`]) : []),
    ...(q ? pages.filter(([label]) => label.toLowerCase().includes(q)).map(([label, page]) => [`${label} (page)`, `#/${page}`]) : [])].slice(0, limit);
}
async function switcher() {
  if (document.querySelector("dialog[open]")) return;
  const rows = (await get("/api/overview")).rows.slice().sort((a, b) => a.symbol.localeCompare(b.symbol));
  let wider = [], renames = {}, names = {}, at = 0;
  const input = h("input", { type: "search", placeholder: "Stock or page", "aria-label": "Stock or page", autocomplete: "off" });
  const list = h("div", { class: "list" });
  const pages = [...JUMP_PAGES];
  const matches = () => jumpMatches(input.value, rows, wider, pages, renames, 8, recentStocks(), names);
  const draw = () => list.replaceChildren(...matches().map(([label, to], i) => h("a", { class: "filing", href: to, "aria-current": i === at ? "true" : null, onclick: () => box.close() }, label)));
  const box = h("dialog", { "aria-label": "Go to stock or page" }, h("form", { onsubmit: (e) => { e.preventDefault(); const chosen = matches()[at];
    if (chosen) location.hash = chosen[1]; box.close(); } }, input), list);
  input.addEventListener("input", () => { at = 0; draw(); });
  input.addEventListener("keydown", (e) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const n = matches().length;
    if (n) { at = (at + step + n) % n; draw(); }
  });
  get("/api/desk").then((cards) => { pages.push(["Intraday desk", "desk"], ...cards.map((c) => [c.title, `desk/${c.key}`])); draw(); }).catch(() => { /* the published copy has no desk */ });
  get("/api/renames").then((r) => { renames = r; draw(); }).catch(() => { /* the published copy has no list */ });
  get("/api/m500/symbols").then((s) => { wider = s; draw(); }).catch(() => { /* no 500 data: the rest still works */ });
  companyNames().then((n) => { names = n; draw(); });
  box.addEventListener("close", () => box.remove());
  document.body.append(box);
  draw();
  box.showModal();
  input.focus();
}

async function review() {
  return reviewNodes(await get("/api/review"));
}

// Holdings go in the body of a POST; the published copy has no such route and shows nothing.
function dividendCash() {
  const box = h("div");
  if (holdings.size) fetch("/api/holdings/dividends", { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "nifty-web" },
    body: JSON.stringify({ holdings: Object.fromEntries(holdings) }) }).then((res) => (res.ok ? res.json() : null)).then((d) => {
    if (!d || !(d.counted || d.not_counted.length || d.not_covered.length)) return;
    box.replaceChildren(card([d.counted ? `About ${rupees(d.total)} in dividends from ${d.counted} ex-date${d.counted === 1 ? "" : "s"} on your holdings in the next ${d.days} days. An estimate from your amounts and the latest stored close, before tax.` : "",
      d.not_counted.length ? ` Not counted (no rupee amount or price): ${d.not_counted.join(", ")}.` : "",
      d.not_covered.length ? ` Ex-dates are known here for Nifty 50 companies only, so not checked: ${d.not_covered.join(", ")}.` : ""].join("").trim()));
  }).catch(() => {});
  return box;
}
async function calendar() {
  const [events, overview] = await Promise.all([get("/api/calendar"), watch.size ? get("/api/overview").catch(() => null) : null]);
  const nodes = calendarNodes(events, new Set([...holdings.keys(), ...watch]), outsideNote(watch, overview?.rows));
  return [...nodes.slice(0, 1), dividendCash(), ...nodes.slice(1)];
}

// One printable page: the stocks you watch or hold, with the numbers that matter.
// Results notices (F-804): a list of ids, never amounts, saved on this computer. The published copy has no such route.
function resultNotices() {
  const box = h("div"), said = h("p", { class: "dim", role: "status" });
  const send = async (on) => {
    const res = await fetch("/api/result-notice", { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "nifty-web" },
      body: JSON.stringify(on ? { on, watch: [...watch], holdings: [...holdings.keys()] } : { on }) }).catch(() => null);
    const out = await res?.json().catch(() => null);
    if (!res?.ok) { said.textContent = typeof out?.detail === "string" ? out.detail : "The app's server did not accept it."; return; }
    said.textContent = on ? "Saved." : "Turned off; the saved list was deleted.";
    draw(out);
  };
  const button = (label, on) => [" ", h("button", { type: "button", onclick: () => send(on) }, label)];
  const draw = (d) => {
    const now = new Set([...watch, ...holdings.keys()]);
    const changed = d.on && (now.size !== d.ids.length || d.ids.some((id) => !now.has(id)));
    box.replaceChildren(h("p", {}, !d.on ? "Results notices are off: a desktop notice after a company you hold or star has had its results meeting."
      : `Results notices are on for ${d.ids.length} stock${d.ids.length === 1 ? "" : "s"}, saved ${d.saved}.${changed ? " Your list here is different now." : ""}`,
    !d.on ? button("Turn on", true) : [changed && now.size ? button("Update the list", true) : "", button("Turn off", false)].flat(Infinity)), said);
  };
  get("/api/result-notice").then(draw).catch(() => {});
  return box;
}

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
      let groups = readGroups();   // a stock already in a group here stays there
      const placed = new Set(Object.values(groups).flat(Infinity));
      for (const [name, ids] of Object.entries(saved.groups || {})) for (const id of ids) if (!placed.has(id)) groups = moveToGroup(groups, id, name);
      saveGroups(groups);
      const mine = readNotes();   // a note already here wins over the one in the file
      for (const [id, text] of Object.entries(saved.notes || {})) if (!mine[id]) writeNote(id, text);
      for (const [key, value] of Object.entries(saved.settings || {})) if (flag(key) == null) setFlag(key, value);   // a choice already made here wins
      note.textContent = `Restored ${saved.watch.length} watched and ${saved.holdings.length} holdings, with the settings not already chosen here. Reload to see them.`;
    } catch { note.textContent = "That file could not be read."; }
  } });
  const save = h("button", { type: "button", class: "primary", onclick: () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify({ watch: [...watch], holdings: [...holdings], notes: readNotes(), groups: readGroups(),
      settings: Object.fromEntries(KEPT.map((k) => [k, flag(k)]).filter(([, v]) => v != null)) })], { type: "application/json" }));
    a.download = "nifty-my-list.json";
    a.click();
    setFlag("backupSaved");
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  } }, "Save my list to a file");
  const share = h("button", { type: "button", onclick: async () => {
    if (!watch.size) { note.textContent = "Star some stocks first."; return; }
    const link = `${location.origin}/#/shared/${encodeURIComponent([...watch].map((id) => id.slice(4)).join(","))}`;
    try { await navigator.clipboard.writeText(link); note.textContent = "Link copied. It contains your watched stocks, not your holdings."; }
    catch { note.textContent = link; }
  } }, "Copy watchlist link");
  return h("div", { class: "card noprint" }, h("div", { class: "controls" }, level, save, share, h("label", {}, "Restore: ", file)), note, resultNotices());
}

async function summary() {
  const data = await get("/api/overview");
  const mine = data.rows.filter((r) => watch.has(r.id) || holdings.has(r.id)).sort((a, b) => (b.h5?.prob_above_usual ?? 0) - (a.h5?.prob_above_usual ?? 0));
  const meeting = (id) => data.upcoming.find((u) => u.id === id)?.date || "–";
  const starred = [...watch].filter((id) => !data.rows.some((r) => r.id === id)), asked = starred.slice(0, 60);
  const [calendar, filed, wider] = await Promise.all([get("/api/calendar").catch(() => null),
    mine.length ? get(`/api/filings?limit=100&instrument=${encodeURIComponent(mine.map((r) => r.id).join(","))}`).catch(() => null) : null, widerStocks(asked)]);
  const exDate = (id) => calendar?.events.find((e) => e.id === id && e.kind === "ex_date")?.date || (calendar ? "–" : "not available");
  const latest = (id) => { const x = filed?.find((f) => f.id === id); return x ? `${x.date}: ${x.category}` : filed ? "–" : "not available"; };
  const body = mine.length ? h("table", { class: "wraps" }, h("thead", {}, h("tr", {}, ["Stock", "5-day chance", "20-day chance", "5-day 9-in-10 move", "Next meeting", "Next ex-date", "Latest filing"].map((c) => h("th", {}, c)))),
    h("tbody", {}, mine.map((r) => h("tr", {}, [r.symbol, pct(r.h5?.prob_above_usual, 0), pct(r.h20?.prob_above_usual, 0), range(r.h5), meeting(r.id), exDate(r.id), latest(r.id)].map((c, i) => h("td", i === 6 ? { class: "wrap" } : {}, c))))))
    : starred.length ? "" : card("Star a stock on ", h("a", { href: "#/today" }, "Today"), ", or add holdings in ", h("a", { href: "#/portfolio" }, "Portfolio"), ", to see them here.");
  const outside = wider.length ? card(h("h2", {}, "Outside the Nifty 50"), h("table", {}, h("thead", {}, h("tr", {}, ["Stock", "Latest move", "Date"].map((c) => h("th", {}, c)))),
    h("tbody", {}, wider.map(({ d }) => h("tr", {}, [h("a", { href: `#/m500/${encodeURIComponent(d.symbol)}` }, d.symbol), signed(d.latest.ret), d.date].map((c) => h("td", {}, c))))))) : "";
  const missing = asked.length - wider.length, unlisted = starred.length - asked.length;
  return [h("a", { href: "#/today", class: "noprint" }, "‹ Today"), ...header("My summary", data.data_date ? `Market data to ${data.data_date}` : ""), notice(data.status),
    mine.length || wider.length ? h("button", { type: "button", class: "primary noprint", onclick: () => print() }, "Print or save as PDF") : "",
    body ? Object.assign(card(body), { tabIndex: 0 }) : "", outside && Object.assign(outside, { tabIndex: 0 }),
    missing ? h("p", { class: "dim" }, `${missing} starred stock(s) outside the Nifty 50 have no figures here.`) : "",
    unlisted ? h("p", { class: "dim" }, `Only the first ${asked.length} of those are listed; ${unlisted} more are not.`) : "", h("p", { class: "noprint" }, h("a", { href: "#/watch" }, "Watchlist side by side")), h("h2", { class: "noprint" }, "Settings and backup"), settingsCard(), h("footer", {}, data.disclaimer)];
}

const intraday = async (...args) => (await import("./intraday.js")).intraday(...args);   // loaded on use: the public copy leaves this file out (D-010)
const desk = async (arg) => (await import("./desk.js")).desk(arg);   // local only, like the intraday page (D-010)
const trades = async () => (await import("./local.js")).trades();   // both loaded on use and left out of the public copy
const limits = async (arg) => (await import("./local.js")).limits(arg);
const journal = async (arg) => (await import("./local.js")).journal(arg);
const portfolio = () => workbench({ get, state, notice, watch, oldName });
const report = () => mixReport({ get, state, notice });
const guide = () => guidePage(get);
const history500 = async () => (await import("./market500.js")).history500();
const sheet = async (id) => (await import("./stock.js")).sheet(id);
const week500 = async () => (await import("./market500.js")).week500();
const routes = { desk, week500, sheet, history500, markets, m500, intraday, preopen, record, review, calendar, shared, watch: myWatch, meetings, today, portfolio, filings, ask, guide, compare, summary, sector, model, system, stock, report, trades, limits, journal };
// A hand-edited or truncated address must give "not found", not a JavaScript error message.
const safeDecode = (s) => { try { return decodeURIComponent(s); } catch { return s; } };
let visit = 0;
// "#/stock/TCS" means the same as "#/stock/NSE:TCS": people type the symbol.
const SYMBOL_PAGES = ["stock", "sheet"], NEEDS_NAME = ["stock", "sheet", "sector"];
const fullId = (v) => (v && !v.includes(":") ? `NSE:${v.toUpperCase()}` : v);
const notFound = () => [h("h1", {}, "Page not found"), card("There is no page at this address. ", h("a", { href: "#/today" }, "Go to Today"), ".")];
// An unreachable server is usually just not started yet: look again every 5 seconds while the error is showing.
function retryWhenReachable(mine) {
  setTimeout(async () => {
    if (mine !== visit) return;
    try { if ((await fetch("/api/overview", { cache: "no-store" })).ok) return route(); } catch { /* still down */ }
    retryWhenReachable(mine);
  }, 5000);
}

// Added after the page so it never delays it; the public copy has no such route and shows nothing.
function staleBanner(mine) {
  get("/api/freshness").then((s) => {
    if (mine !== visit || !s.stale) return;
    view.prepend(h("div", { class: "card notice", role: "status" }, `Prices are ${s.behind} weekdays old: the newest are from ${s.newest}.`,
      s.updated ? ` Last successful update: ${s.updated}. ` : " ", h("a", { href: "#/system" }, "Refresh on the System page")));
  }).catch(() => {});
}

// The page's own date when its subtitle has one, else the newest market date this device has seen.
function pageDate(sub) {
  const own = String(sub || "").match(/\d{4}-\d{2}-\d{2}/);
  if (own) return own[0];
  try { const to = JSON.parse(flag("lastData")).to; return `market data to ${to} (latest seen)`; } catch { return ""; }
}

async function route() {
  const [, name = "today", arg] = location.hash.split("/");
  const page = !name ? today : !arg && NEEDS_NAME.includes(name) ? notFound : Object.hasOwn(routes, name) ? routes[name] : notFound;   // "#/stock/" names nothing
  const mine = ++visit;
  for (const a of document.querySelectorAll("nav a")) {
    const on = a.hash === `#/${name === "desk" && innerWidth > 760 ? "desk" : name === "record" ? "model" : name === "report" ? "portfolio" : name === "trades" || name === "limits" || name === "journal" ? "system" : ["preopen", "stock", "markets", "history500", "week500", "sheet", "m500", "intraday", "shared", "meetings", "guide", "review", "calendar", "compare", "summary", "sector", "desk"].includes(name) ? "today" : name}`;
    on ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current");
  }
  let content, offline = false;
  const slow = setTimeout(() => { if (mine === visit) view.replaceChildren(h("p", { class: "empty", role: "status" }, "Loading…")); }, 300);
  const stuck = setTimeout(() => { if (mine === visit) view.replaceChildren(h("p", { class: "empty", role: "status" }, "Still loading. The connection is slow."),
    h("p", {}, h("button", { type: "button", class: "primary", onclick: () => route() }, "Try again"))); }, 8000);
  try { content = await page(SYMBOL_PAGES.includes(name) ? fullId(arg && safeDecode(arg)) : arg && safeDecode(arg)); }
  catch (err) { offline = err instanceof TypeError; content = [h("h1", {}, "Page not available"), card(h("strong", {}, "Could not load this page. "), navigator.onLine === false || err instanceof TypeError ? "The app's server on this computer is not running. Double-click Nifty Analyser.command in the project folder; this page reloads by itself once it is up." : err.message, offline && lastDataLine(flag("lastData")) ? h("p", { class: "dim" }, lastDataLine(flag("lastData"))) : "", h("p", {}, h("button", { type: "button", class: "primary", onclick: () => route() }, "Try again")))]; }
  clearTimeout(slow);
  clearTimeout(stuck);
  if (mine !== visit) return;
  if (offline) retryWhenReachable(mine);
  view.replaceChildren(...content.flat(Infinity).filter(Boolean));
  window.scrollTo(0, 0);
  if (name !== "today") staleBanner(mine); // Today carries its own age notice
  if (!offline) view.append(reportButton(() => ({ address: location.hash || "#/today", title: view.querySelector("h1")?.textContent, asOf: pageDate(view.querySelector(".sub")?.textContent) })));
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
