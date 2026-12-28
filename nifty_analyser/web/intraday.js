// Intraday page for the Nifty 500: where stocks stand on completed 5-minute bars. Descriptive only; server text goes in with textContent (ui.js h).
import { h, card, header, breadthCard, reach, readJson, pageError, csvHead, csvCell, regimeNote } from "./ui.js";

const api = async (path) => {
  const r = await reach(path, { cache: "no-store" });
  if (!r.ok) {
    const why = r.status === 400 ? (await r.json().catch(() => ({}))).detail : null; // says which condition was wrong
    throw new Error(r.status === 503 ? "No intraday data yet. Run: python3 scripts/snapshot_states.py" : why || "Not available.");
  }
  return readJson(r);
};
const TAP = "min-height:44px;min-width:44px"; // touch targets of at least 44 px
// v is a fraction. Scale after the null test: null * 100 is 0 and would print a missing price as "0.0%".
const signed = (v, d = 1) => (v == null ? "–" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v * 100).toFixed(d)}%`);
const vwap = (v) => (v == null ? "VWAP unknown" : v ? "above VWAP" : "below VWAP");
const frac = (v, d = 1) => (v == null ? "–" : `${(v * 100).toFixed(d)}%`);
const times = (v) => (v == null ? "–" : `${v.toFixed(1)}×`);
const LABEL = { all: "All 500", large: "Large", mid: "Mid", small: "Small" };
const link = (sym) => `#/m500/${encodeURIComponent(sym)}`;
const COLUMNS = [["rvol", "Volume against usual pace (×)"], ["ret", "Move since previous close (fraction)"], ["ret_open", "Move since the open (fraction)"],
  ["vwap_dist", "Distance from VWAP (fraction)"], ["pos_in_range", "Position in the day's range (0 to 1)"], ["trend_5m", "5-minute trend state (−1, 0, 1)"],
  ["above_vwap", "Above VWAP (true or false)"], ["stale", "Data is stale (true or false)"], ["bars_today", "Bars completed today"]];
const OPS = [[">", "is above"], [">=", "is at least"], ["<", "is below"], ["<=", "is at most"], ["==", "equals"]];

const stateRows = (rows) => (rows.length ? [h("div", { class: "row head", "aria-hidden": "true" }, h("span", {}, "Stock"), h("span", {}, "Group"), h("span", {}, "Move"), h("span", {}, "Pace and VWAP")),
  ...rows.map((r) => h("a", { class: "row", href: link(r.symbol) }, h("strong", {}, r.symbol), h("span", { class: "dim" }, `${LABEL[r.segment] || ""}${r.stale ? " · stale" : ""}`),
    h("span", {}, signed(r.ret)), h("span", { class: "dim" }, `${times(r.rvol)} pace · ${vwap(r.above_vwap)}`)))] : []);
const pages = (d, page, go) => [h("button", { type: "button", style: TAP, disabled: page === 0, onclick: () => go(page - 1) }, "Previous"),
  h("button", { type: "button", style: TAP, disabled: page + 1 >= (d.pages || 1), onclick: () => go(page + 1) }, "Next")];

function savedScans(names) {
  const title = h("h2", {}, "Saved scans");
  if (!names.length) return [title, card("No saved scans yet.")];
  const pick = h("select", { "aria-label": "Saved scan", style: TAP + ";max-width:100%" }, names.map((n) => h("option", { value: n }, n)));
  const count = h("p", { class: "dim", role: "status" }), out = h("div", { class: "list" }), pager = h("p", { class: "links" });
  async function run(page) {
    const d = await api(`/api/i500/scans/${encodeURIComponent(pick.value)}?page=${page}`).catch((e) => ({ rows: [], total: 0, pages: 0, error: e.message }));
    count.textContent = d.error || `${pick.value}: ${d.total === 1 ? "1 name matches" : `${d.total} names match`} (page ${page + 1} of ${Math.max(d.pages, 1)}).`;
    out.replaceChildren(...stateRows(d.rows));
    pager.replaceChildren(...pages(d, page, run));
  }
  return [title, h("div", { style: "display:flex;flex-wrap:wrap;gap:8px" }, pick, h("button", { type: "button", class: "primary", style: TAP, onclick: () => run(0) }, "Run saved scan")), count, out, pager];
}

function replayViewer(days) {
  const title = h("h2", {}, "Replay a past session");
  if (!days.length) return [title, card("No session is stored for replay yet.")];
  const day = h("select", { "aria-label": "Replay day", style: TAP }, [...days].reverse().map((d) => h("option", { value: d }, d)));
  const end = h("select", { "aria-label": "Bar end", style: TAP });
  const banner = h("div", { class: "card notice", role: "status" }), count = h("p", { class: "dim", role: "status" }), out = h("div", { class: "list" }), pager = h("p", { class: "links" });
  const fail = (e) => { count.textContent = e.message; out.replaceChildren(); pager.replaceChildren(); };
  async function run(page) {
    const d = await api(`/api/i500/replay/${day.value}/${end.value}?page=${page}`).catch((e) => { fail(e); });
    if (!d) return;
    banner.textContent = `Replay, not live: ${day.value} as it stood after the bar ending ${end.value}.`;
    count.textContent = `${d.total} names (page ${page + 1} of ${Math.max(d.pages, 1)}).`;
    out.replaceChildren(...stateRows(d.rows));
    pager.replaceChildren(...pages(d, page, run));
  }
  async function bars() {
    load.disabled = true;
    end.replaceChildren(); out.replaceChildren(); pager.replaceChildren(); count.textContent = ""; banner.textContent = "Replay, not live.";
    const d = await api(`/api/i500/replay/${day.value}`).catch((e) => { fail(e); });
    if (!d) return;
    end.replaceChildren(...d.bars.map((b) => h("option", { value: b }, b)));
    end.value = d.bars[d.bars.length - 1];
    load.disabled = false;
  }
  banner.textContent = "Replay, not live.";
  const load = h("button", { type: "button", class: "primary", style: TAP, onclick: () => run(0) }, "Show replay");
  day.addEventListener("change", bars);
  end.addEventListener("change", () => run(0));
  bars();
  return [title, banner, h("div", { style: "display:flex;flex-wrap:wrap;gap:8px" }, day, end, load), count, out, pager];
}

// The server escapes the rows; the source and as-of rows every download carries go on top.
async function exportScan(url, asOf) {
  const r = await reach(url, { cache: "no-store" });
  if (!r.ok) throw new Error(`Export failed (${r.status}).`);
  const head = csvHead("Intraday states from completed 5-minute bars (Yahoo, stored on this computer)", asOf).map((row) => row.map(csvCell).join(",")).join("\n");
  const a = h("a", { href: URL.createObjectURL(new Blob(["\ufeff", head, "\n", await r.text()], { type: "text/csv" })), download: "intraday-scan.csv" });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function scanner(asOf) {
  const state = { conds: [], page: 0, sort: "rvol" };
  const chips = h("p", { class: "links" }), out = h("div", { class: "list" }), count = h("p", { class: "dim", role: "status" }), pager = h("p", { class: "links" });
  const col = h("select", { "aria-label": "Column", style: TAP }, COLUMNS.map(([v, t]) => h("option", { value: v }, t)));
  const op = h("select", { "aria-label": "Condition", style: TAP }, OPS.map(([v, t]) => h("option", { value: v }, t)));
  const val = h("input", { type: "text", inputmode: "decimal", "aria-label": "Value", placeholder: "e.g. 2", style: TAP + ";max-width:8rem" });
  const params = (extra = {}) => { const p = new URLSearchParams({ sort: state.sort, size: 50, page: state.page, ...extra }); state.conds.forEach((c) => p.append("cond", c.join("|"))); return p; };
  async function run() {
    chips.replaceChildren(...state.conds.map((c, i) => h("button", { type: "button", style: TAP, "aria-label": `Remove condition ${c.join(" ")}`,
      onclick: () => { state.conds.splice(i, 1); state.page = 0; run(); } }, `${c[0]} ${c[1]} ${c[2]} ×`)));
    const d = await api(`/api/i500/scan?${params()}`).catch((e) => ({ rows: [], total: 0, pages: 0, error: e.message }));
    count.textContent = d.error ? d.error : `${d.total === 1 ? "1 name matches" : `${d.total} names match`} (page ${state.page + 1} of ${Math.max(d.pages, 1)}).`;
    out.replaceChildren(...(d.rows.length ? [h("div", { class: "row head", "aria-hidden": "true" }, h("span", {}, "Stock"), h("span", {}, "Group"), h("span", {}, "Move"), h("span", {}, "Pace and VWAP"))] : []), ...d.rows.map((r) => h("a", { class: "row", href: link(r.symbol) }, h("strong", {}, r.symbol), h("span", { class: "dim" }, `${LABEL[r.segment] || ""}${r.stale ? " · stale" : ""}`),
      h("span", {}, signed(r.ret)), h("span", { class: "dim" }, `${times(r.rvol)} pace · ${vwap(r.above_vwap)}`))));
    pager.replaceChildren(h("button", { type: "button", style: TAP, disabled: state.page === 0, onclick: () => { state.page--; run(); } }, "Previous"),
      h("button", { type: "button", style: TAP, disabled: state.page + 1 >= (d.pages || 1), onclick: () => { state.page++; run(); } }, "Next"),
      h("button", { type: "button", style: TAP, onclick: async () => {
        const all = await api(`/api/i500/scan?${params({ size: 500, page: 0 })}`).catch(() => null);
        if (all) download("intraday-scan.csv", [["symbol", "segment", "ret", "rvol", "vwap_dist", "above_vwap"], ...all.rows.map((r) => [r.symbol, r.segment, r.ret, r.rvol, r.vwap_dist, r.above_vwap])]);
      } }, "Export CSV"));
  }
  const add = () => {
    const raw = val.value.trim().toLowerCase();
    if (!raw) { count.textContent = "Type a value first."; return; }
    state.conds.push([col.value, op.value, raw]); state.page = 0; val.value = ""; run();
  };
  run();
  return [h("h2", {}, "Scanner"), h("p", { class: "dim" }, "Combine conditions on any state column. Every condition must hold; a missing value never matches."),
    h("div", { class: "controls", style: "display:flex;flex-wrap:wrap;gap:8px" }, col, op, val, h("button", { type: "button", class: "primary", style: TAP, onclick: add }, "Add condition")),
    chips, count, out, pager];
}

function names(title, items) {
  return h("section", {}, h("h2", {}, title), items.length ? h("div", { class: "list names" }, h("div", { class: "row head", "aria-hidden": "true" }, h("span", {}, "Stock"), h("span", {}, "Sector"), h("span", {}, "Move"), h("span", {}, "Own move")),
    items.map((r) => h("a", { class: "row", href: link(r.symbol), "aria-label": `${r.symbol}, ${r.sector || "no sector"}, move ${signed(r.ret)}, own move ${signed(r.own)}` },
      h("strong", {}, r.symbol), h("span", { class: "dim" }, r.sector || ""), h("span", {}, signed(r.ret)), h("span", { class: "dim" }, signed(r.own))))) : card("None right now."));
}

const breadth = (b) => breadthCard("Breadth", Object.entries(b).map(([k, v]) => ({ label: LABEL[k] || k, up: v.advancers, down: v.decliners, total: v.names,
  facts: `of ${v.names} names${v.missing ? `, ${v.missing} without a comparable move` : ""} · ${v.above_vwap_share == null ? "–" : Math.round(v.above_vwap_share * 100)}% above VWAP · ${v.new_day_highs} at a day high · ${v.new_day_lows} at a day low · spread ${v.dispersion_pct == null ? "–" : Number(v.dispersion_pct).toFixed(1)}%` })));

export async function intraday() {
  const [health, breadth_, play] = await Promise.all([api("/api/i500/health"), api("/api/i500/breadth"), api("/api/i500/play")]).catch((e) => [pageError(e)]);
  const back = h("a", { href: "#/markets" }, "‹ Nifty 500");
  if (!health || health.error) return [back, ...header("Intraday", "Where each stock stands"), card(health?.error || "Not available.")];
  const asof = new Date(health.as_of);
  const day = health.as_of.slice(0, 10);
  const today = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
  const time = health.as_of.slice(11, 16);
  const tiles = breadth(breadth_.breadth);
  return [back, ...header("Intraday", `Completed 5-minute bars to ${time} on ${day} (India time)`),
    day !== today ? h("div", { class: "card notice", role: "status" }, `This is the last stored session, ${day}. It is not live.`) : null,
    health.stale_names ? h("div", { class: "card notice", role: "status" }, `${health.stale_names} names have no new bar for over 10 minutes.`) : null,
    tiles, h("div", { class: "duo" }, names("Leaders by own move", play.leaders.slice(0, 5)), names("Laggards by own move", play.laggards.slice(0, 5))),
    names("Names that stand out", play.in_play.slice(0, 10)), ...scanner(),
    h("footer", {}, "Describes where stocks stand on completed bars. It says nothing about what a price will do. Own move is what is left after the market and the stock's sector moves are taken out.")];
}
