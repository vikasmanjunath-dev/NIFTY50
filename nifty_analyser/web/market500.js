// Nifty 500 pages: descriptions of what happened, never a cause or a direction call. Server text goes in with textContent (ui.js h).
import { pct, h, card, stat, header, chart, breadthCard, readView, writeView, reach, readJson, pageError, csvHead, csvCell, regimeNote } from "./ui.js";
import { quant500Screen, quant500Stock } from "./quant.js";
import { get, star, shortHistory, longTerm, watch, companyNames } from "./common.js";
import { holdings } from "./portfolio.js";
import { ownLinks } from "./stock.js";

const api = async (path) => {
  const r = await reach(path, { cache: "no-store" });
  if (!r.ok) throw new Error(r.status === 503 ? "Nifty 500 data has not been built yet." : "Not available.");
  return readJson(r);
};
const signed = (v, d = 1) => (v == null ? "–" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${(Math.abs(v) * 100).toFixed(d)}%`);
const times = (v) => (v == null ? "–" : `${v.toFixed(1)}×`);
const LABEL = { large: "Large", mid: "Mid", small: "Small" };
const TAP = "min-height:44px;min-width:44px"; // touch targets of at least 44 px
const link = (sym) => `#/m500/${encodeURIComponent(sym)}`;
const back = () => h("a", { href: "#/today" }, "‹ Today");

const row = (r) => h("a", { class: "row", href: link(r.symbol), "aria-label": `${r.symbol}, ${LABEL[r.segment] || ""} ${r.sector || "no sector"}, move ${signed(r.ret)}, ${times(r.rel_volume)} usual volume` }, h("strong", {}, r.symbol),
  h("span", { class: "dim" }, `${LABEL[r.segment] || ""} · ${r.sector || "no sector"}`), h("span", {}, signed(r.ret)),
  h("span", { class: "dim" }, `${times(r.rel_volume)} volume`));

const head = () => h("div", { class: "row head", "aria-hidden": "true" }, ["Stock", "Group", "Move", "Volume"].map((t) => h("span", {}, t)));
const listOf = (rows) => h("div", { class: "list" }, rows.length ? head() : null, rows.map(row));

const SORT_CHOICES = [["surprise", "Size of move versus usual"], ["ret", "Move"], ["rel_volume", "Volume versus usual"], ["own_part", "Own move"],
  ["dist_52w_high", "Distance from 52-week high"], ["delivery_pct", "Delivery share"], ["symbol", "Name"]];

function screener(day, arg) {
  const given = readView(arg, ["segment", "sector", "sort", "page"]);
  const q = { segment: given.segment in LABEL ? given.segment : "", sector: given.sector || "",
    sort: SORT_CHOICES.some(([v]) => v === given.sort) ? given.sort : "surprise", page: /^\d{1,3}$/.test(given.page) ? Number(given.page) : 0 };
  let latest = 0; // a slow answer to an older choice must not overwrite a newer one
  const out = h("div", { class: "list" }), pager = h("p", { class: "links" }), count = h("p", { class: "dim", role: "status" });
  const select = (label, key, options) => h("label", { style: "display:flex;flex-direction:column;max-width:100%" }, `${label} `, h("select", { style: TAP, onchange: (e) => { q[key] = e.target.value; q.page = 0; draw(); } },
    ...options.map(([v, t]) => h("option", { value: v, selected: v === q[key] }, t))));
  const query = () => new URLSearchParams({ segment: q.segment, sector: q.sector, sort: q.sort, page: q.page }).toString();
  async function draw() {
    const mine = ++latest;
    if (latest > 1) writeView("markets", q);
    const d = await api(`/api/m500/screen?${query()}`).catch((e) => ({ rows: [], total: 0, page: 0, page_size: 50, sectors: [], error: e.message }));
    if (mine !== latest) return;
    if (d.error) { out.replaceChildren(card(d.error)); return; }
    out.replaceChildren(...(d.rows.length ? [head(), ...d.rows.map(row)] : [card("No stocks match.")]));
    count.textContent = `${d.total} stocks · page ${d.page + 1} of ${Math.max(1, Math.ceil(d.total / d.page_size))}`;
    pager.replaceChildren(
      h("button", { type: "button", style: TAP, disabled: q.page === 0, onclick: () => { q.page--; draw(); } }, "Previous"),
      h("button", { type: "button", style: TAP, disabled: (q.page + 1) * d.page_size >= d.total, onclick: () => { q.page++; draw(); } }, "Next"),
      h("button", { type: "button", style: TAP, onclick: async () => {
        const res = await fetch(`/api/m500/screen.csv?${new URLSearchParams({ segment: q.segment, sector: q.sector, sort: q.sort })}`).catch(() => null);
        if (!res || !res.ok) { count.textContent = "The export is not available right now."; return; }
        const a = document.createElement("a"); // the server already quotes every cell, so the text is saved as it came
        a.href = URL.createObjectURL(new Blob(["\ufeff" + csvHead("NSE daily price and filing files", day.date).map((r) => r.map(csvCell).join(",")).join("\n") + "\n" + await res.text()], { type: "text/csv" }));
        a.download = "nifty500-screen.csv"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      } }, "Export CSV"));
    if (sectorBox.options.length === 1) { sectorBox.replaceChildren(...[["", "All sectors"], ...d.sectors.map((s) => [s, s])].map(([v, t]) => h("option", { value: v, selected: v === q.sector }, t))); }
  }
  const sectorBox = h("select", { style: TAP, onchange: (e) => { q.sector = e.target.value; q.page = 0; draw(); } }, h("option", { value: "" }, "All sectors"));
  const controls = h("div", { class: "links", style: "display:flex;flex-wrap:wrap;gap:8px 16px" },
    select("Size", "segment", [["", "All"], ["large", "Large"], ["mid", "Mid"], ["small", "Small"]]),
    h("label", { style: "display:flex;flex-direction:column;max-width:100%" }, "Sector ", sectorBox),
    select("Sort by", "sort", SORT_CHOICES));
  draw();
  return [h("h2", {}, "Screener"), controls, count, out, pager];
}

const compact = (v) => (v == null ? "–" : v >= 1e7 ? `${(v / 1e7).toFixed(1)} cr` : v >= 1e5 ? `${(v / 1e5).toFixed(1)} lakh` : v.toFixed(0));
function briefCard(b) {
  if (!b || !b.in_play.length) return null;
  const line = (r) => h("a", { class: "filing brief", style: "display:block;padding:10px 18px", href: link(r.symbol) }, h("strong", {}, `${r.symbol} `), `${LABEL[r.segment] || ""} · own move ${signed(r.own)}`,
    r.volume_z != null && r.volume_z >= 2 ? ` · volume ${r.volume_z.toFixed(1)} spreads above the day's usual` : "", h("br"),
    h("span", { class: "dim" }, [r.usual_range ? `A usual day spans ${pct(r.usual_range.median)} (middle half ${pct(r.usual_range.low)} to ${pct(r.usual_range.high)}, last ${r.usual_range.n} days)` : "",
      r.usual_volume ? ` · usual volume ${compact(r.usual_volume.median)} shares` : "", r.meeting_next_day ? ` · a board meeting is announced for ${r.meeting_on}` : "",
      r.limit_day ? " · closed at a price limit" : ""].join("")));
  return [h("h2", {}, "Before the next session"), h("p", { class: "dim" }, b.note), h("div", { class: "list" }, b.in_play.map(line)),
    b.unverified.length ? h("p", { class: "dim" }, `Left out because the move is too large to trust yet (likely a split, bonus or demerger not in the data): ${b.unverified.map((u) => `${u.symbol} ${signed(u.ret)}`).join(", ")}.`) : null];
}

function sectorTable(s) {
  if (!s?.rows?.length) return null;
  const cell = (r, n) => (r[`median_${n}`] == null ? "–" : `${signed(r[`median_${n}`])}, ${pct(r[`up_${n}`], 0)} up`);
  return [h("h2", {}, "By sector"), h("p", { class: "dim" }, `Median move and share of names up, to ${s.date}. A sector marked * has fewer than 5 names: read it as those names, not the sector.`),
    h("div", { class: "card", tabindex: 0 }, h("table", {}, h("thead", {}, h("tr", {}, ["Sector", "Names", "1 session", "5 sessions", "20 sessions"].map((c) => h("th", { scope: "col" }, c)))),
      h("tbody", {}, s.rows.map((r) => h("tr", {}, [`${r.sector}${r.few ? " *" : ""}`, r.names, cell(r, 1), cell(r, 5), cell(r, 20)].map((c) => h("td", {}, c)))))))];
}

const thinNote = (n) => (n > 0 ? ` ${n} left out because they trade too thinly (outside the 750 most traded stocks over the past six months).` : "");

export async function markets(arg) {
  const d = await api("/api/m500/day").catch(pageError);
  const brief = await api("/api/m500/brief").catch(() => null);
  const sectors = await api("/api/m500/sectors").catch(() => null);
  if (d.error) return [back(), ...header("Nifty 500", "Every stock in the index"), card(d.error)];
  const tiles = breadthCard("How the day went", d.segments.map((s) => ({ label: LABEL[s.segment], up: s.up, down: s.down, total: s.stocks,
    facts: `of ${s.stocks} · median ${signed(s.median_ret)} · spread ${pct(s.dispersion)} · ${s.at_52w_high} at a 52-week high, ${s.at_52w_low} at a low` })), ["rose", "fell"]);
  return [back(), ...header("Nifty 500", `What happened on ${d.date}`), d.stale ? h("div", { class: "card notice", role: "status" }, `These figures are ${d.age_days} days old. Run the daily refresh.`) : null,
    tiles, h("p", { class: "links" }, h("a", { href: "#/history500" }, "Week by week"), h("a", { href: "#/week500" }, "This week"), longTerm() ? null : h("a", { href: "#/intraday" }, "Intraday: where stocks stand now")), ...(briefCard(brief) || []),
    d.counted < d.tracked ? h("p", { class: "dim" }, `Counts ${d.counted} of the ${d.tracked} stocks tracked.`, thinNote(d.tracked - d.counted - d.unverified),
      d.unverified ? ` ${d.unverified} left out because the price data for the day is not trusted.` : "") : "",
    ...(sectorTable(sectors) || []),
    h("h2", {}, "Biggest rises"), listOf(d.gainers),
    h("h2", {}, "Biggest falls"), listOf(d.losers),
    h("h2", {}, "Unusually large moves"), d.unusual.length ? h("div", { class: "list" }, d.unusual.map((u) =>
      h("a", { class: "filing", href: link(u.symbol) }, u.text, u.board_meeting ? " A board meeting was held that day." : "", u.filings?.length ? ` Filed that day: ${u.filings.join("; ")}.` : ""))) : card("None today."),
    ...screener(d, arg), quant500Screen(), h("footer", {}, d.note, " Describes the day; it does not forecast, explain or recommend."),
    h("footer", {}, "Large = Nifty 100, mid = Midcap 150, small = Smallcap 250, by today's official lists.")];
}


export async function history500() {
  const out = h("div", { "aria-live": "polite" });
  let latest = 0;
  const draw = async (segment) => {
    const mine = ++latest;
    const d = await api(`/api/m500/history?segment=${segment}`).catch(pageError);
    if (mine !== latest) return;
    if (d.error) return out.replaceChildren(card(d.error));
    if (!d.weeks.length) return out.replaceChildren(card("No weeks are stored for this group yet."));
    const w = d.weeks, last = w.at(-1);
    const graph = (title, key, format) => [h("h2", {}, title), card(chart([{ values: w.map((x) => x[key] ?? 0) }], w.map((x) => x.week_to), format))];
    out.replaceChildren(h("p", { class: "dim" }, `${last.stocks} ${LABEL[d.segment].toLowerCase()}-cap stocks, ${w.length} weeks to ${last.week_to}. Source: NSE daily price files.`),
      ...graph("Share of stocks that rose, average day of the week", "share_up", (v) => pct(v, 0)),
      ...graph("Typical day's median move", "median_ret", (v) => signed(v)),
      ...graph("How far apart the moves were", "dispersion", (v) => pct(v)),
      h("details", { class: "card" }, h("summary", {}, "Show figures"), h("div", { style: "overflow-x:auto" }, h("table", {},
        h("thead", {}, h("tr", {}, ["Week to", "Days", "Rose", "Median move", "Spread", "Stock-days at 52-week high", "at low"].map((c) => h("th", { scope: "col" }, c)))),
        h("tbody", {}, [...w].reverse().map((x) => h("tr", {}, [x.week_to, x.days, pct(x.share_up, 0), signed(x.median_ret, 2), pct(x.dispersion), x.highs, x.lows].map((c) => h("td", {}, c)))))))));
  };
  const pick = h("select", { style: TAP, onchange: (e) => draw(e.target.value) }, Object.entries(LABEL).map(([v, t]) => h("option", { value: v }, `${t} cap`)));
  await draw("large");
  return [h("a", { href: "#/markets" }, "‹ Nifty 500"), ...header("Market history", "Week by week: how many stocks rose and how far they moved. It describes the past."),
    h("div", { class: "controls" }, h("label", {}, "Group ", pick)), out];
}

// `mine`: symbols you watch or hold; they are listed first and nothing about them is sent.
export function weekNodes(d, mine) {
  const first = (rows) => [...rows].sort((a, b) => mine.has(b.symbol) - mine.has(a.symbol));
  const item = (r, text) => h("a", { class: "filing", href: link(r.symbol) }, h("strong", {}, r.symbol), mine.has(r.symbol) ? [" ", h("span", { class: "badge" }, "Yours")] : "", ` ${text}`);
  const block = (title, rows, text, none, cap) => [h("h2", {}, `${title} (${rows.length})`), rows.length
    ? h("div", { class: "list" }, first(rows).slice(0, cap).map((r) => item(r, text(r)))) : card(none),
    rows.length > cap ? h("p", { class: "dim" }, `The first ${cap} are shown, yours before the rest.`) : null];
  return [h("a", { href: "#/markets" }, "‹ Nifty 500"), ...header("Week in review", `${d.from} to ${d.to}. It describes the week; it does not forecast.`),
    ...block("Moves far outside the usual size", d.breaks, (r) => `${r.date} · ${signed(r.ret)}, ${times(r.times)} its usual daily move`, "No move passed 3 times a stock's usual size.", 20),
    ...block("Results meetings held", d.results, (r) => r.date, "No results meetings are on file for this week.", 30),
    ...block("Meetings in the next 7 days", d.ahead, (r) => `${r.date}${r.results ? " · results" : ""}`, "No meetings are on file for the next 7 days.", 30)];
}

export async function week500() {
  const d = await api("/api/m500/week").catch(pageError);
  if (d.error) return [back(), ...header("Week in review", ""), card(d.error)];
  return weekNodes(d, new Set([...watch, ...holdings.keys()].map((id) => id.split(":").pop())));
}

const PATTERN = { bear_engulfing: "bearish engulfing", bull_engulfing: "bullish engulfing" };
const words = (k) => PATTERN[k] || String(k).replaceAll("_", " ");
// Where the stock stands on completed 5-minute bars. Facts only: a pattern is named with what the study found, never as a call (R-23, R-18).
function intradayPanel(d, dailyClose) {
  if (!d || d.error) return null;
  const s = d.state, day = s.bar_end.slice(0, 10), time = s.bar_end.slice(11, 16), ev = d.pattern_evidence;
  const pats = String(s.patterns || "").match(/[a-z0-9_]+/g) || [];   // pattern names are snake_case words
  const path = (d.path || []).filter((p) => p.vwap != null);
  const evidence = ev ? `Across ${Object.values(ev.class_counts).reduce((a, b) => a + b, 0)} pattern tests in the Nifty 500 research, ${Object.entries(ev.class_counts).sort().map(([k, v]) => `${v} reached only class ${k}`).join(", ")}; the best class the data allows is ${ev.best_class_possible}. A pattern here describes the last bar. It is not a signal.` : "No pattern study is stored, so a pattern here is only a description of the last bar.";
  const ratio = dailyClose ? s.last_close / dailyClose : 1;
  const withheld = s.withheld ? ` ${s.withheld}` : "";
  const basis = ratio > 1.5 || ratio < 0.67 ? " Prices here are as traded. The daily figures are already adjusted for a split or bonus whose ex-date is still ahead, so the two are on different scales." : "";
  return [h("h2", {}, "Intraday"), h("p", { class: "dim" }, `Completed 5-minute bars to ${time} on ${day}${s.stale ? ". No new bar for over 10 minutes" : ""}. The last bar's price can differ from the official close, which is the average price of the final half hour.${basis}${withheld}`),
    s.hist_sessions && regimeNote(day, s.hist_sessions) ? h("p", { class: "dim" }, regimeNote(day, s.hist_sessions)) : null,
    h("div", { class: "grid" }, stat("Since previous close", signed(s.ret, 2), `last ${s.last_close.toFixed(2)}`), stat("Since the open", signed(s.ret_open, 2), `open ${s.open.toFixed(2)}`),
      stat("Against VWAP", signed(s.vwap_dist, 2), s.above_vwap ? "above the average traded price" : "below the average traded price"),
      stat("Place in the day's range", `${Math.round(s.pos_in_range * 100)}%`, `low ${s.day_low.toFixed(2)} to high ${s.day_high.toFixed(2)}`),
      stat("Volume against usual pace", s.rvol == null ? "–" : times(s.rvol), s.hist_sessions ? `usual volume and its time-of-day shape, ${s.hist_sessions} earlier sessions; the opening bar is left out` : "not enough history"),
      stat("Trend, 5-minute bars", ["falling", "flat", "rising"][(s.trend_5m ?? 0) + 1], "by the last completed bars")),
    path.length > 4 ? [h("h2", {}, `Price and VWAP, ${d.replay_day}${d.replay_day === day ? "" : " (an earlier session)"}`), chart([{ name: "Price", values: path.map((p) => p.last_close) }, { name: "VWAP", values: path.map((p) => p.vwap) }], path.map((p) => p.replay_end), (v) => v.toFixed(1))] : null,
    h("p", { class: "dim" }, pats.length ? `Pattern on the last bar: ${pats.map(words).join(", ")}. ${evidence}` : `No pattern on the last bar. ${evidence}`)];
}

export async function m500(symbol) {
  if (!symbol) return markets();   // #/m500 on its own: the list to pick a name from
  const d = await api(`/api/m500/stock/${encodeURIComponent(symbol)}`).catch(pageError);
  const live = await api(`/api/i500/stock/${encodeURIComponent(symbol)}`).catch(() => null);   // the intraday panel is optional: no state file, no panel
  if (d.error) return [h("a", { href: "#/markets" }, "‹ Nifty 500"), h("h1", {}, "Not found"), card(d.error)];
  const l = d.latest;
  const f = d.forecast, company = (await companyNames())[d.symbol];
  // A Nifty 50 company that changed its ticker keeps its old id everywhere else, so the star must use that one.
  const id = (await get("/api/overview").catch(() => null))?.rows.find((r) => r.symbol === d.symbol)?.id || `NSE:${d.symbol}`;
  return [h("a", { href: "#/markets" }, "‹ Nifty 500"), h("h1", {}, d.symbol, " ", star(id)), ownLinks(`NSE:${d.symbol}`), company ? h("p", { class: "dim" }, company) : "", h("p", { class: "sub" }, `${LABEL[d.segment] || "Unsized"} cap · ${d.sector || "no sector"} · ${d.date}`),
    d.warning ? h("div", { class: "card notice", role: "note" }, d.warning) : null,
    d.short_history ? h("div", { class: "card notice", role: "note" }, shortHistory(d.short_history)) : null,
    l.limit_day ? h("div", { class: "card notice", role: "note" }, "The close was at a price limit, so the day's range understates the move.") : null,
    d.unverified_days?.length ? h("p", { class: "dim" }, `Large one-day changes here that no source confirms, left out of measures: ${d.unverified_days.slice(-5).map((u) => `${u.date} (${signed(u.ret, 0)})`).join(", ")}${d.unverified_days.length > 5 ? ` and ${d.unverified_days.length - 5} earlier` : ""}.`) : null,
    h("h2", {}, "The day's move"),
    h("div", { class: "grid" }, stat("Move", signed(l.ret, 2), `close ${l.close}`), stat("Market part", signed(l.market_part, 2), "the average stock that day"),
      stat("Sector part", signed(l.sector_part, 2), `${d.sector} versus the market`), stat("Own part", signed(l.own_part, 2), "what is left")),
    h("h2", {}, "How it traded"),
    h("div", { class: "grid" }, stat("Versus usual move", times(l.surprise == null ? null : Math.abs(l.surprise)), "of its own last 60 days"), stat("Opening gap", signed(l.gap, 2), "yesterday's close to the open"),
      stat("Open to close", signed(l.intraday, 2), "inside the day"), stat("Volume", times(l.rel_volume), "of its usual"), stat("Trades", times(l.rel_trades), "of its usual"),
      stat("Close versus VWAP", signed(l.close_vs_vwap, 2), "average traded price"), stat("Delivery", l.delivery_pct == null ? "–" : `${l.delivery_pct.toFixed(0)}%`,
        l.delivery_vs_usual == null ? "" : `${l.delivery_vs_usual > 0 ? "+" : "−"}${Math.abs(l.delivery_vs_usual).toFixed(0)} points versus usual`),
      stat("52-week high", signed(l.dist_52w_high), "distance below it"), stat("52-week low", signed(l.dist_52w_low), "distance above it")),
    d.forecast_status ? h("div", { class: "card notice", role: "note" }, d.forecast_status === "HALTED" ? "Forecasts are withheld: the kill switch is on."
      : "Forecasts are withheld: the data is out of date.") : null,
    f ? [h("h2", {}, "Forecast: size of moves, not direction"), h("div", { class: "grid" }, stat("Busy week", pct(f.prob_above_usual, 0), "chance the next 5 days move more than usual"),
      stat("90% range, 5 days", `${pct(f.move_low_90)} to +${pct(f.move_high_90)}`, "expected price move"))] : null,
    ...((!longTerm() && intradayPanel(live, l.close)) || []),
    quant500Stock(d.symbol),
    h("h2", {}, "Last 10 days"), h("div", { class: "list" }, d.series.slice(-10).reverse().map((s) =>
      h("div", { class: "filing" }, h("strong", {}, s.date), ` · ${signed(s.ret, 2)} · ${times(s.rel_volume)} volume`))),
    h("footer", {}, "Describes what happened. Research output, not investment advice.")];
}
